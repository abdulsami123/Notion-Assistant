from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import Optional, AsyncGenerator
import json
import os
from subconscious import Subconscious
import asyncio
from functools import partial

from server.core.database import get_db
from server.models.notes import Note

from server.utilities.embedding import embedding_generator

from server.schemas.revision import ChatRequest

router = APIRouter(prefix="", tags=["revision"])

# Initialize Subconscious client
SUBCONSCIOUS_API_KEY = os.getenv("SUBCONSCIOUS_API_KEY")
client = Subconscious(api_key=SUBCONSCIOUS_API_KEY)



async def get_query_embedding(question: str) -> list[float]:
    """
    Generate embedding for the user's question using sentence-transformers.
    Runs synchronously-blocking embedding generation in a thread pool to avoid blocking the event loop.
    """
    try:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(
            None,                                    # default thread pool executor (ThreadPoolExecutor) with min(32, os.cpu_count() + 4) worker threads
            embedding_generator.generate_embedding,  # embedding function passed as callable
            question                                 
        )
    except Exception as e:
        raise RuntimeError(f"Failed to generate embedding: {str(e)}") from e


async def fetch_relevant_chunks(
    db: AsyncSession,
    page_id: str,
    query_embedding: list[float],
    top_k: int = 5
) -> list[Note]:
    """
    Fetch most relevant note chunks using cosine similarity.
    
    """
    query = (
        select(
            Note.id,
            Note.page_id,
            Note.page_title,
            Note.topic,
            Note.content,
            Note.chunk_index,
            Note.created_at,
            Note.updated_at
        )
        .where(Note.page_id == page_id)
        .order_by(Note.embedding.cosine_distance(query_embedding))
        .limit(top_k)
    )
    result = await db.execute(query)
    # CHANGE: Since we're selecting specific columns, we need to map them back to Note objects
    # or work with Row objects. For simplicity, let's fetch full objects but be aware of performance.
    
    # Alternative approach - fetch full Note objects:
    query = (
        select(Note)
        .where(Note.page_id == page_id)
        .order_by(Note.embedding.cosine_distance(query_embedding))
        .limit(top_k)
    )
    result = await db.execute(query)
    return result.scalars().all()


def build_context_prompt(notes: list[Note], question: str, page_title: str) -> str:
    """
    Build a structured prompt with context from relevant notes.
    """
    context_parts = []
    for note in notes:
        context_parts.append(
            f"[Chunk {note.chunk_index}] Topic: {note.topic}\n{note.content}"
        )
    
    context = "\n\n".join(context_parts)
    
    prompt = f"""You are a helpful AI assistant with access to documentation about "{page_title}".

Below is relevant context from the documentation:

{context}

User Question: {question}

Instructions:
- Answer the question using the provided context
- If the context doesn't contain enough information, say so clearly
- Be concise and accurate
- Reference specific chunks when relevant (e.g., "According to Chunk 0...")
- If you need to make assumptions, state them clearly

Please provide a helpful answer:"""
    
    return prompt


async def stream_llm_response(
    instructions: str,
    question: str,
    use_web_search: bool = False,
    temperature: float = 0.7
) -> AsyncGenerator[str, None]:
    """
    Stream response from Subconscious LLM API.
    Yields SSE-formatted messages.
    """
    try:
        # Prepare tools
        tools = []
        if use_web_search:
            tools.append({"type": "platform", "id": "web_search"})
        
        # CHANGE: Wrapped the synchronous client.stream() in run_in_executor
        # to avoid blocking the event loop during the streaming operation
        loop = asyncio.get_running_loop()
        
        # Create a wrapper function for the synchronous stream
        def sync_stream():
            events = []
            for event in client.stream(
                engine="tim-gpt",
                input={
                    "instructions": instructions,
                    "tools": tools,
                    "temperature": temperature,
                },
            ):
                events.append(event)
            return events
        
        # Run in executor and collect events
        events = await loop.run_in_executor(None, sync_stream)
        
        # Yield SSE-formatted events
        for event in events:
            if event.type == "delta":
                yield f"data: {json.dumps({'type': 'content', 'data': event.content})}\n\n"
            elif event.type == "done":
                yield f"data: {json.dumps({'type': 'done', 'run_id': event.run_id})}\n\n"
            elif event.type == "error":
                yield f"data: {json.dumps({'type': 'error', 'message': str(event)})}\n\n"
    
    except Exception as e:
        error_msg = f"Streaming error: {str(e)}"
        yield f"data: {json.dumps({'type': 'error', 'message': error_msg})}\n\n"
    
    finally:
        yield "data: [DONE]\n\n"


@router.post("/stream")
async def chat_with_context(
    request: ChatRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Chat endpoint with streaming SSE response.
    
    Flow:
    1. Generate embedding for user's question
    2. Fetch relevant note chunks using vector similarity
    3. Build context-aware prompt
    4. Stream LLM response back to client
    
    Returns Server-Sent Events (SSE) stream with:
    - type: 'content' - Text chunks from LLM
    - type: 'done' - Completion with run_id
    - type: 'error' - Error messages
    - [DONE] - Stream termination
    """
    

    # Check for page existence and retrieve page_title in a single query
    page_check_query = (
        select(Note.page_id, Note.page_title)
        .where(Note.page_id == request.page_id)
        .limit(1)
    )
    page_result = await db.execute(page_check_query)
    page_row = page_result.first()
    
    if not page_row:
        raise HTTPException(
            status_code=404,
            detail=f"No notes found for page_id: {request.page_id}"
        )
    
    # Extract page_title from the row tuple
    # page_row is a tuple: (page_id, page_title)
    page_title = page_row[1]  # Get page_title from tuple
    
    try:
        # Step 1: Generate embedding for question
        query_embedding = await get_query_embedding(request.question)
        
        # Step 2: Fetch relevant chunks
        relevant_notes = await fetch_relevant_chunks(
            db=db,
            page_id=request.page_id,
            query_embedding=query_embedding,
            top_k=request.top_k
        )
        
        if not relevant_notes:
            raise HTTPException(
                status_code=404,
                detail="No relevant content found for this question"
            )
        
        # Step 3: Build context prompt
        instructions = build_context_prompt(
            notes=relevant_notes,
            question=request.question,
            page_title=page_title
        )
        
        # Step 4: Stream LLM response
        return StreamingResponse(
            stream_llm_response(
                instructions=instructions,
                question=request.question,
                use_web_search=request.use_web_search,
                temperature=request.temperature
            ),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",  # Disable nginx buffering
            }
        )
    
    except RuntimeError as e:
        # CHANGE: Added specific handling for embedding generation errors
        raise HTTPException(
            status_code=500,
            detail=f"Embedding generation failed: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error processing chat request: {str(e)}"
        )


@router.get("/health")
async def chat_health():
    """Health check for chat service"""
    return {
        "status": "healthy",
        "service": "revision",  
        "embedding_configured": True,  
        "llm_api": "subconscious"
    }