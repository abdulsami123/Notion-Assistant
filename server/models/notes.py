from sqlalchemy import Column, Integer, String, Text, TIMESTAMP, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func
from pgvector.sqlalchemy import Vector
from server.core.database import Base  # Your Base declaration
import uuid


class Note(Base):
    __tablename__ = "notes"

    # Primary Key
    id = Column(
        Integer,
        primary_key=True,
        autoincrement=True,
        index=True
    )

    # Page Information
    page_id = Column(
        Text,
        nullable=False,
        index=True,
        comment="Unique identifier for the page (from Notion)"
    )

    page_title = Column(
        Text,
        nullable=False,
        comment="Title of the page"
    )

    # Content
    topic = Column(
        Text,
        nullable=False,
        comment="Topic or section name of the chunk"
    )

    content = Column(
        Text,
        nullable=False,
        comment="Actual content of the note chunk"
    )

    # Vector Embedding
    embedding = Column(
        Vector(768),  # 768 dimensions - adjust based on your embedding model
        nullable=False,
        comment="Vector embedding for semantic search"
    )

    # Chunk Management
    chunk_index = Column(
        Integer,
        nullable=False,
        comment="Index of this chunk within the page (0-based)"
    )

    # Timestamps
    created_at = Column(
        TIMESTAMP(timezone=True),
        nullable=False,
        server_default=func.now(),
        comment="Timestamp when the record was created"
    )

    updated_at = Column(
        TIMESTAMP(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
        comment="Timestamp when the record was last updated"
    )

    # Indexes
    __table_args__ = (
        # Unique constraint on page_id + chunk_index combination
        Index(
            'notes_page_id_chunk_index_key',
            'page_id', 'chunk_index',
            unique=True
        ),
        # Index for vector similarity search (IVFFLAT)
        Index(
            'notes_embedding_idx',
            'embedding',
            postgresql_using='ivfflat',
            postgresql_with={'lists': 100},
            postgresql_ops={'embedding': 'vector_cosine_ops'}
        ),
        # Index for page_id lookups (already created by index=True, but explicit here)
        Index('notes_page_id_idx', 'page_id', postgresql_using='btree'),
        # Index for topic searches
        Index('notes_topic_idx', 'topic', postgresql_using='btree'),
        # Primary key index (implicit)
        Index('notes_pkey', 'id', unique=True, postgresql_using='btree'),
    )

    def __repr__(self):
        return f"<Note(id={self.id}, page_id='{self.page_id}', chunk={self.chunk_index})>"

    def to_dict(self, include_embedding=False):
        """Convert model to dictionary"""
        data = {
            "id": self.id,
            "page_id": self.page_id,
            "page_title": self.page_title,
            "topic": self.topic,
            "content": self.content,
            "chunk_index": self.chunk_index,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }
        if include_embedding:
            data["embedding"] = self.embedding
        return data