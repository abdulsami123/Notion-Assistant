from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import List
from server.schemas.notes import PageNotes,PaginatedNotesResponse,NoteChunk

from server.models.notes import Note  # Your SQLAlchemy model

from server.core.database import get_db
router = APIRouter(prefix="", tags=["notes"])





@router.get("/", response_model=PaginatedNotesResponse)
async def get_notes(
    page: int = Query(1, ge=1, description="Page number (1-indexed)"),
    page_size: int = Query(10, ge=1, le=100, description="Number of pages per response"),
    db: AsyncSession = Depends(get_db)
):
    """
    Retrieve notes grouped by page_id with pagination.
    
    - **page**: Current page number (starts at 1)
    - **page_size**: Number of page groups to return (default 10)
    
    Returns all note chunks for each page_id, compressed into a single row per page.
    """
    
    # Calculate offset
    offset = (page - 1) * page_size
    
    # Get total count of unique pages
    count_query = select(func.count(func.distinct(Note.page_id)))
    total_pages_result = await db.execute(count_query)
    total_pages = total_pages_result.scalar_one()
    
    # Get distinct page_ids with pagination
    page_ids_query = (
        select(Note.page_id)
        .distinct()
        .order_by(Note.page_id)
        .offset(offset)
        .limit(page_size)
    )
    page_ids_result = await db.execute(page_ids_query)
    page_ids = [row[0] for row in page_ids_result.fetchall()]
    
    if not page_ids:
        return PaginatedNotesResponse(
            pages=[],
            total_pages=total_pages,
            current_page=page,
            page_size=page_size,
            has_next=False,
            has_previous=page > 1
        )
    
    # Fetch all notes for these page_ids (excluding embedding for performance)
    notes_query = (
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
        .where(Note.page_id.in_(page_ids))
        .order_by(Note.page_id, Note.chunk_index)
    )
    notes_result = await db.execute(notes_query)
    notes = notes_result.all()
    
    # Group notes by page_id
    pages_dict = {}
    for note in notes:
        if note.page_id not in pages_dict:
            pages_dict[note.page_id] = {
                "page_id": note.page_id,
                "page_title": note.page_title,
                "chunks": [],
                "first_created": note.created_at,
                "last_updated": note.updated_at
            }
        
        # Update timestamps
        if note.created_at < pages_dict[note.page_id]["first_created"]:
            pages_dict[note.page_id]["first_created"] = note.created_at
        if note.updated_at > pages_dict[note.page_id]["last_updated"]:
            pages_dict[note.page_id]["last_updated"] = note.updated_at
        
        # Add chunk
        pages_dict[note.page_id]["chunks"].append(
            NoteChunk(
                chunk_index=note.chunk_index,
                topic=note.topic,
                content=note.content,
                created_at=note.created_at,
                updated_at=note.updated_at
            )
        )
    
    # Convert to PageNotes objects
    pages_list = [
        PageNotes(
            page_id=data["page_id"],
            page_title=data["page_title"],
            total_chunks=len(data["chunks"]),
            chunks=data["chunks"],
            first_created=data["first_created"],
            last_updated=data["last_updated"]
        )
        for data in pages_dict.values()
    ]
    
    # Calculate pagination metadata
    has_next = (offset + page_size) < total_pages
    has_previous = page > 1
    
    return PaginatedNotesResponse(
        pages=pages_list,
        current_page=page,
        page_size=page_size,
        total_pages=total_pages,
        has_next=has_next,
        has_previous=has_previous
    )


@router.get("/{page_id}", response_model=PageNotes)
async def get_notes_by_page_id(
    page_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Retrieve all note chunks for a specific page_id.
    
    - **page_id**: The unique page identifier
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
        .order_by(Note.chunk_index)
    )
    result = await db.execute(query)
    notes = result.all()
    
    if not notes:
        raise HTTPException(
            status_code=404, 
            detail=f"No notes found for page_id: {page_id}"
        )
    
    chunks = []
    first_created = notes[0].created_at
    last_updated = notes[0].updated_at
    
    for note in notes:
        chunks.append(
            NoteChunk(
                chunk_index=note.chunk_index,
                topic=note.topic,
                content=note.content,
                created_at=note.created_at,
                updated_at=note.updated_at
            )
        )
        
        if note.created_at < first_created:
            first_created = note.created_at
        if note.updated_at > last_updated:
            last_updated = note.updated_at
    
    return PageNotes(
        page_id=notes[0].page_id,
        page_title=notes[0].page_title,
        total_chunks=len(chunks),
        chunks=chunks,
        first_created=first_created,
        last_updated=last_updated
    )