
from typing import Optional
from pydantic import BaseModel, Field

# Request Models
class ChatRequest(BaseModel):
    """Chat request with question and context"""
    page_id: str = Field(..., description="Page ID to provide context from")
    question: str = Field(..., description="User's question")
    top_k: int = Field(5, ge=1, le=20, description="Number of relevant chunks to retrieve")
    temperature: Optional[float] = Field(0.7, ge=0, le=2, description="LLM temperature")
    use_web_search: bool = Field(False, description="Enable web search tool")