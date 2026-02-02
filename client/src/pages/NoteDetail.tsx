import { useParams, useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { notesApi } from '../services/api';
import '../styles/NoteDetail.css';

function NoteDetail() {
  const { pageId } = useParams<{ pageId: string }>();
  const navigate = useNavigate();

  const { data, isLoading, error } = useQuery({
    queryKey: ['note', pageId],
    queryFn: () => notesApi.getNoteByPageId(pageId!),
    enabled: !!pageId,
  });

  const formatDate = (dateString: string) => {
    const date = new Date(dateString);
    return date.toLocaleString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  };

  if (isLoading) {
    return (
      <div className="note-detail-container">
        <div className="loading">Loading note...</div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="note-detail-container">
        <div className="error">
          Error loading note: {error instanceof Error ? error.message : 'Unknown error'}
        </div>
        <button onClick={() => navigate('/')} className="back-button">
          Back to Notes
        </button>
      </div>
    );
  }

  if (!data) {
    return (
      <div className="note-detail-container">
        <div className="empty-state">Note not found</div>
        <button onClick={() => navigate('/')} className="back-button">
          Back to Notes
        </button>
      </div>
    );
  }

  return (
    <div className="note-detail-container">
      <button onClick={() => navigate('/')} className="back-button">
        ← Back to Notes
      </button>

      <div className="note-detail-header">
        <h1 className="note-detail-title">{data.page_title}</h1>
        <div className="note-detail-meta">
          <span>Page ID: {data.page_id}</span>
          <span>{data.total_chunks} chunk{data.total_chunks !== 1 ? 's' : ''}</span>
          <span>Created: {formatDate(data.first_created)}</span>
          <span>Updated: {formatDate(data.last_updated)}</span>
        </div>
        <div className="note-detail-actions">
          <button
            className="wizard-button chat-button"
            onClick={() => navigate(`/notes/${data.page_id}/chat`)}
          >
            💬 Chat
          </button>
          <button
            className="wizard-button revision-button"
            onClick={() => navigate(`/notes/${data.page_id}/revision`)}
          >
            📝 Revision
          </button>
        </div>
      </div>

      <div className="note-detail-chunks">
        {data.chunks
          .sort((a, b) => a.chunk_index - b.chunk_index)
          .map((chunk) => (
            <div key={chunk.chunk_index} className="note-chunk">
              <div className="chunk-header">
                <h3 className="chunk-topic">{chunk.topic || `Chunk ${chunk.chunk_index}`}</h3>
                <span className="chunk-index">#{chunk.chunk_index}</span>
              </div>
              <div className="chunk-content">{chunk.content}</div>
              <div className="chunk-footer">
                <span>Created: {formatDate(chunk.created_at)}</span>
                {chunk.updated_at !== chunk.created_at && (
                  <span>Updated: {formatDate(chunk.updated_at)}</span>
                )}
              </div>
            </div>
          ))}
      </div>
    </div>
  );
}

export default NoteDetail;
