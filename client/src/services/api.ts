import { PaginatedNotesResponse, PageNotes } from '../types/notes';

const API_BASE_URL = '/api/notes';

export const notesApi = {
  /**
   * Fetch paginated notes
   */
  async getNotes(page: number = 1, pageSize: number = 10): Promise<PaginatedNotesResponse> {
    const response = await fetch(`${API_BASE_URL}/?page=${page}&page_size=${pageSize}`);
    
    if (!response.ok) {
      throw new Error(`Failed to fetch notes: ${response.statusText}`);
    }
    
    return response.json();
  },

  /**
   * Fetch notes for a specific page_id
   */
  async getNoteByPageId(pageId: string): Promise<PageNotes> {
    const response = await fetch(`${API_BASE_URL}/${pageId}`);
    
    if (!response.ok) {
      if (response.status === 404) {
        throw new Error(`Note with page_id "${pageId}" not found`);
      }
      throw new Error(`Failed to fetch note: ${response.statusText}`);
    }
    
    return response.json();
  },
};
