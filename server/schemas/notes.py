"""
This file contains the Pydantic models for Notes
"""


from pydantic import BaseModel, Field
from datetime import datetime
from typing import List

# Response Models
class NoteChunk(BaseModel):
    """Individual note chunk within a page"""
    chunk_index: int
    topic: str
    content: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class PageNotes(BaseModel):
    """Aggregated notes for a single page"""
    page_id: str
    page_title: str
    total_chunks: int
    chunks: List[NoteChunk]
    first_created: datetime
    last_updated: datetime


class PaginatedNotesResponse(BaseModel):
    """Paginated response container"""
    pages: List[PageNotes]
    total_pages: int
    current_page: int
    page_size: int
    has_next: bool
    has_previous: bool