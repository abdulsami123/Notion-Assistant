export interface NoteChunk {
  chunk_index: number;
  topic: string;
  content: string;
  created_at: string;
  updated_at: string;
}

export interface PageNotes {
  page_id: string;
  page_title: string;
  total_chunks: number;
  chunks: NoteChunk[];
  first_created: string;
  last_updated: string;
}

export interface PaginatedNotesResponse {
  pages: PageNotes[];
  total_pages: number;
  current_page: number;
  page_size: number;
  has_next: boolean;
  has_previous: boolean;
}
