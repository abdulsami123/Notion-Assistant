import { ChatRequest } from '../types/chat';

const API_BASE_URL = '/api/revision';

export const chatApi = {
  /**
   * Send a chat message using POST with streaming response
   * Returns a ReadableStream for Server-Sent Events
   */
  async streamChatPost(request: ChatRequest): Promise<ReadableStream<Uint8Array> | null> {
    try {
      const response = await fetch(`${API_BASE_URL}/stream`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(request),
      });

      if (!response.ok) {
        throw new Error(`Failed to start chat: ${response.statusText}`);
      }

      if (!response.body) {
        throw new Error('Response body is null');
      }

      return response.body;
    } catch (error) {
      console.error('Error starting chat stream:', error);
      throw error;
    }
  },
};
