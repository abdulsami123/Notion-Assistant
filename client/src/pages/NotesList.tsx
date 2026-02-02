import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { notesApi } from '../services/api';
import type { NoteChunk } from '../types/notes';   // verbatimModuleSyntax forces developers to be explicit about what is a type and what is a value
import '../styles/NotesList.css';

function NotesList() {
  const [page, setPage] = useState(1);
  const pageSize = 10;
  const navigate = useNavigate();

  const { data, isLoading, error } = useQuery({
    queryKey: ['notes', page, pageSize],
    queryFn: () => notesApi.getNotes(page, pageSize),
  });

  const handleNoteClick = (pageId: string) => {
    navigate(`/notes/${pageId}`);
  };

  const getExcerpt = (chunks: NoteChunk[] | undefined) => {
    if (!chunks || chunks.length === 0) return 'No content available';
    
    // Get the first chunk's content and truncate it
    const firstContent = chunks[0].content || '';
    const maxLength = 150;
    
    if (firstContent.length <= maxLength) {
      return firstContent;
    }
    
    return firstContent.substring(0, maxLength).trim() + '...';
  };

  const formatDate = (dateString: string) => {
    const date = new Date(dateString);
    return date.toLocaleDateString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
    });
  };

  if (isLoading) {
    return (
      <div className="notes-list-container">
        <div className="loading">Loading notes...</div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="notes-list-container">
        <div className="error">
          Error loading notes: {error instanceof Error ? error.message : 'Unknown error'}
        </div>
      </div>
    );
  }

  if (!data || data.pages.length === 0) {
    return (
      <div className="notes-list-container">
        <div className="empty-state">No notes found</div>
      </div>
    );
  }

  return (
    <div className="notes-list-container">
      <h1 className="notes-list-title">Notes</h1>
      
      <div className="notes-list">
        {data.pages.map((note) => (
          <div
            key={note.page_id}
            className="note-bar"
            onClick={() => handleNoteClick(note.page_id)}
          >
            <div className="note-bar-content">
              <h2 className="note-bar-title">{note.page_title}</h2>
              <p className="note-bar-excerpt">{getExcerpt(note.chunks)}</p>
              <div className="note-bar-meta">
                <span className="note-bar-chunks">{note.total_chunks} chunk{note.total_chunks !== 1 ? 's' : ''}</span>
                <span className="note-bar-date">Updated: {formatDate(note.last_updated)}</span>
              </div>
            </div>
            <div className="note-bar-arrow">→</div>
          </div>
        ))}
      </div>

      {data.total_pages > 1 && (
        <div className="pagination">
          <button
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            disabled={!data.has_previous}
            className="pagination-button"
          >
            Previous
          </button>
          <span className="pagination-info">
            Page {data.current_page} of {data.total_pages}
          </span>
          <button
            onClick={() => setPage((p) => p + 1)}
            disabled={!data.has_next}
            className="pagination-button"
          >
            Next
          </button>
        </div>
      )}
    </div>
  );
}

export default NotesList;
