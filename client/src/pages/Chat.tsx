import { useState, useRef, useEffect } from 'react';
import { useParams, useNavigate, useLocation } from 'react-router-dom';
import { chatApi } from '../services/chatApi';
import type { ChatMessage } from '../types/chat';   // verbatimModuleSyntax forces developers to be explicit about what is a type and what is a value
import '../styles/Chat.css';

function Chat() {
  const { pageId } = useParams<{ pageId: string }>();
  const navigate = useNavigate();
  const location = useLocation();
  const isRevision = location.pathname.includes('/revision');
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const abortControllerRef = useRef<AbortController | null>(null);
  const streamingTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const handleSend = async () => {
    if (!input.trim() || !pageId || isLoading) return;

    const userMessage: ChatMessage = {
      id: Date.now().toString(),
      role: 'user',
      content: input.trim(),
      timestamp: new Date(),
    };

    setMessages((prev) => [...prev, userMessage]);
    setInput('');
    setIsLoading(true);
    setError(null);

    // Create assistant message placeholder
    const assistantMessageId = (Date.now() + 1).toString();
    const assistantMessage: ChatMessage = {
      id: assistantMessageId,
      role: 'assistant',
      content: '',
      timestamp: new Date(),
    };
    setMessages((prev) => [...prev, assistantMessage]);

    // Abort any previous request
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    abortControllerRef.current = new AbortController();

    try {
      const stream = await chatApi.streamChatPost({
        page_id: pageId,
        question: userMessage.content,
        top_k: 5,
        temperature: 0.7,
        use_web_search: false,
      });

      if (!stream) {
        throw new Error('Failed to get response stream');
      }

      const reader = stream.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      let accumulatedContent = '';
      let isStreaming = false;
      let streamQueue: string[] = [];
      let currentStreamIndex = 0;

      // Helper function to extract answer from JSON
      const extractAnswer = (content: string): string | null => {
        try {
          const trimmed = content.trim();
          if (trimmed.startsWith('{')) {
            let braceCount = 0;
            let jsonEnd = -1;
            for (let i = 0; i < trimmed.length; i++) {
              if (trimmed[i] === '{') braceCount++;
              if (trimmed[i] === '}') {
                braceCount--;
                if (braceCount === 0) {
                  jsonEnd = i;
                  break;
                }
              }
            }
            if (jsonEnd > 0) {
              const parsed = JSON.parse(trimmed.substring(0, jsonEnd + 1));
              if (parsed.answer && typeof parsed.answer === 'string') {
                return parsed.answer;
              }
              if (parsed.reasoning && Array.isArray(parsed.reasoning) && parsed.reasoning.length > 0) {
                const last = parsed.reasoning[parsed.reasoning.length - 1];
                if (last.conclusion) return last.conclusion;
                if (last.answer) return last.answer;
              }
            }
          }
        } catch (e) {
          // Not complete JSON yet
        }
        return null;
      };

      // Stream text character by character with proper queuing
      const startStreaming = (text: string) => {
        if (isStreaming) return; // Already streaming
        
        isStreaming = true;
        streamQueue = text.split('');
        currentStreamIndex = 0;
        
        const streamNext = () => {
          if (currentStreamIndex < streamQueue.length) {
            const char = streamQueue[currentStreamIndex];
            setMessages((prev) =>
              prev.map((msg) =>
                msg.id === assistantMessageId
                  ? { ...msg, content: text.substring(0, currentStreamIndex + 1) }
                  : msg
              )
            );
            currentStreamIndex++;
            streamingTimeoutRef.current = setTimeout(streamNext, 15); // 15ms per character
          } else {
            isStreaming = false;
            setIsLoading(false);
          }
        };
        
        streamNext();
      };

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() || '';

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            const data = line.slice(6);
            
            if (data === '[DONE]') {
              // Final processing: extract answer and stream it
              const answer = extractAnswer(accumulatedContent);
              if (answer) {
                // Clear any existing content and stream the answer
                setMessages((prev) =>
                  prev.map((msg) =>
                    msg.id === assistantMessageId ? { ...msg, content: '' } : msg
                  )
                );
                startStreaming(answer);
              } else {
                // Not JSON, just show accumulated content
                if (accumulatedContent && !isStreaming) {
                  startStreaming(accumulatedContent);
                } else {
                  setIsLoading(false);
                }
              }
              return;
            }

            try {
              const event = JSON.parse(data);
              
              if (event.type === 'content' && event.data) {
                accumulatedContent += event.data;
                
                // Check if it's JSON
                const isJson = accumulatedContent.trim().startsWith('{');
                
                if (isJson) {
                  // For JSON, wait until we can extract the answer
                  const answer = extractAnswer(accumulatedContent);
                  if (answer && !isStreaming) {
                    // We have a complete answer, start streaming it
                    startStreaming(answer);
                  }
                  // If JSON is not complete yet, don't display anything
                } else {
                  // Plain text - stream immediately if not already streaming
                  if (!isStreaming) {
                    startStreaming(accumulatedContent);
                  }
                }
              } else if (event.type === 'done') {
                // Final check for answer extraction
                const answer = extractAnswer(accumulatedContent);
                if (answer && !isStreaming) {
                  setMessages((prev) =>
                    prev.map((msg) =>
                      msg.id === assistantMessageId ? { ...msg, content: '' } : msg
                    )
                  );
                  startStreaming(answer);
                } else if (!isStreaming) {
                  setIsLoading(false);
                }
              } else if (event.type === 'error') {
                setError(event.message || 'An error occurred');
                setIsLoading(false);
              }
            } catch (e) {
              console.error('Error parsing SSE event:', e);
            }
          }
        }
      }

      setIsLoading(false);
    } catch (err) {
      if (err instanceof Error && err.name === 'AbortError') {
        return;
      }
      setError(err instanceof Error ? err.message : 'Failed to send message');
      setIsLoading(false);
      setMessages((prev) =>
        prev.map((msg) =>
          msg.id === assistantMessageId
            ? { ...msg, content: msg.content || 'Error: Failed to get response' }
            : msg
        )
      );
    }
  };

  const handleKeyPress = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <div className="chat-container">
      <div className="chat-header">
        <button onClick={() => navigate(`/notes/${pageId}`)} className="back-button">
          ← Back to Note
        </button>
        <h1 className="chat-title">{isRevision ? '📝 Revision Assistant' : '💬 Chat Assistant'}</h1>
        {pageId && <p className="chat-subtitle">Page ID: {pageId}</p>}
      </div>

      {error && (
        <div className="chat-error">
          {error}
          <button onClick={() => setError(null)} className="error-dismiss">×</button>
        </div>
      )}

      <div className="chat-messages">
        {messages.length === 0 && (
          <div className="chat-empty">
            <p>
              {isRevision
                ? 'Start a revision session by asking questions about this note.'
                : 'Start a conversation by asking a question about this note.'}
            </p>
            <p className="chat-hint">The assistant will use the note content to answer your questions.</p>
          </div>
        )}
        {messages.map((message) => (
          <div
            key={message.id}
            className={`chat-message ${message.role === 'user' ? 'user-message' : 'assistant-message'}`}
          >
            <div className="message-header">
              <span className="message-role">{message.role === 'user' ? 'You' : 'Assistant'}</span>
              <span className="message-time">
                {message.timestamp.toLocaleTimeString('en-US', {
                  hour: '2-digit',
                  minute: '2-digit',
                })}
              </span>
            </div>
            <div className="message-content">
              {message.content || (message.role === 'assistant' && isLoading ? '...' : '')}
            </div>
          </div>
        ))}
        {isLoading && messages[messages.length - 1]?.role === 'user' && (
          <div className="chat-message assistant-message">
            <div className="message-header">
              <span className="message-role">Assistant</span>
            </div>
            <div className="message-content">
              <span className="typing-indicator">...</span>
            </div>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      <div className="chat-input-container">
        <textarea
          className="chat-input"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyPress={handleKeyPress}
          placeholder={isRevision ? 'Ask a revision question...' : 'Ask a question about this note...'}
          rows={1}
          disabled={isLoading}
        />
        <button
          className="chat-send-button"
          onClick={handleSend}
          disabled={!input.trim() || isLoading}
        >
          Send
        </button>
      </div>
    </div>
  );
}

export default Chat;
