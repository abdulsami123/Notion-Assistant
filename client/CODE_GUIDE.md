# Client Codebase Guide

## 📚 Overview

This is a **React + TypeScript** frontend application built with **Vite** that provides a user interface for viewing and interacting with notes. It's a Single Page Application (SPA) that communicates with a FastAPI backend.

---

## 🎯 Basic Knowledge Required

### Essential Concepts

1. **JavaScript/TypeScript Fundamentals**
   - Variables, functions, objects, arrays
   - Async/await and Promises
   - ES6+ features (arrow functions, destructuring, spread operator)
   - TypeScript basics (types, interfaces, type annotations)

2. **React Core Concepts**
   - Components (functional components)
   - JSX syntax
   - Props and State (`useState`)
   - Hooks (`useState`, `useEffect`, `useRef`, `useParams`, `useNavigate`)
   - Event handling

3. **React Router**
   - Routing and navigation
   - Route parameters (`:pageId`)
   - Programmatic navigation

4. **HTTP & APIs**
   - REST API concepts
   - Fetch API
   - Server-Sent Events (SSE) / Streaming responses
   - JSON data format

5. **CSS**
   - Basic styling
   - CSS classes and selectors
   - Flexbox/Grid layouts

---

## 📁 Project Structure

```
client/
├── src/
│   ├── main.tsx              # Application entry point
│   ├── App.tsx               # Root component with routing
│   ├── pages/                # Page components
│   │   ├── NotesList.tsx     # List of all notes
│   │   ├── NoteDetail.tsx    # Individual note view
│   │   └── Chat.tsx          # Chat interface
│   ├── services/             # API service functions
│   │   ├── api.ts            # Notes API calls
│   │   └── chatApi.ts        # Chat/Revision API calls
│   ├── types/                # TypeScript type definitions
│   │   ├── notes.ts          # Note-related types
│   │   └── chat.ts           # Chat-related types
│   ├── styles/               # CSS files
│   │   ├── NotesList.css
│   │   ├── NoteDetail.css
│   │   └── Chat.css
│   └── components/          # Reusable components (currently empty)
├── package.json              # Dependencies and scripts
├── vite.config.ts          # Vite build configuration
└── tsconfig.json             # TypeScript configuration
```

---

## 🔑 Key Files Explained

### 1. `main.tsx` - Application Entry Point

**What it does:**
- Initializes React and renders the app into the DOM
- Sets up React Query for data fetching/caching
- Wraps the app in providers (QueryClientProvider)

**Key concepts:**
- `createRoot()` - React 18 way to render apps
- `QueryClient` - Manages server state and caching
- `StrictMode` - Development tool for catching issues

```typescript
// Creates a query client with default options
const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 1000 * 60 * 5, // Cache data for 5 minutes
      refetchOnWindowFocus: false, // Don't refetch when window regains focus
    },
  },
})
```

---

### 2. `App.tsx` - Routing Configuration

**What it does:**
- Defines all routes/pages in the application
- Handles navigation between pages

**Routes:**
- `/` → NotesList (home page)
- `/notes/:pageId` → NoteDetail (view a specific note)
- `/notes/:pageId/chat` → Chat interface
- `/notes/:pageId/revision` → Revision interface (uses Chat component)

**Key concepts:**
- `BrowserRouter` - Enables client-side routing
- `Routes` & `Route` - Define URL paths and their components
- `:pageId` - Dynamic route parameter

---

### 3. `services/api.ts` - Notes API Service

**What it does:**
- Contains functions to fetch data from the backend
- Handles HTTP requests to `/api/notes` endpoints

**Functions:**
- `getNotes(page, pageSize)` - Fetches paginated list of notes
- `getNoteByPageId(pageId)` - Fetches a specific note by ID

**Key concepts:**
- `fetch()` - Browser API for HTTP requests
- `async/await` - Handle asynchronous operations
- Error handling with try/catch
- Promise-based API

```typescript
// Example: Fetching notes
const response = await fetch(`${API_BASE_URL}/?page=${page}&page_size=${pageSize}`);
if (!response.ok) {
  throw new Error(`Failed to fetch notes: ${response.statusText}`);
}
return response.json(); // Parse JSON response
```

---

### 4. `services/chatApi.ts` - Chat API Service

**What it does:**
- Handles streaming chat responses
- Manages Server-Sent Events (SSE) connections

**Key concepts:**
- `ReadableStream` - For handling streaming data
- `TextDecoder` - Converts binary data to text
- SSE format parsing (`data: ...`)

---

### 5. `types/notes.ts` - Type Definitions

**What it does:**
- Defines TypeScript interfaces for note-related data
- Ensures type safety throughout the app

**Interfaces:**
- `NoteChunk` - Individual chunk of a note
- `PageNotes` - All chunks for a page
- `PaginatedNotesResponse` - Paginated list response

**Key concepts:**
- TypeScript interfaces - Define object shapes
- Type safety - Catches errors at compile time

---

### 6. `pages/NotesList.tsx` - Notes List Page

**What it does:**
- Displays a list of all notes in a bar/card style
- Shows pagination controls
- Handles clicking on notes to navigate to detail view

**Key React concepts:**
- `useState` - Manages page number state
- `useQuery` (React Query) - Fetches and caches data
- `useNavigate` - Programmatic navigation
- Conditional rendering (loading, error, empty states)

**Data flow:**
1. Component mounts → `useQuery` triggers
2. Fetches data from API → Updates cache
3. Component re-renders with data
4. User clicks note → Navigate to detail page

---

### 7. `pages/NoteDetail.tsx` - Note Detail Page

**What it does:**
- Shows full content of a single note
- Displays all chunks in order
- Provides buttons to open Chat/Revision interfaces

**Key concepts:**
- `useParams` - Gets route parameters (`:pageId`)
- Dynamic data fetching based on URL
- Component composition

---

### 8. `pages/Chat.tsx` - Chat Interface

**What it does:**
- Provides a chat interface for asking questions about notes
- Handles streaming responses from the backend
- Parses JSON responses to extract answers

**Key concepts:**
- `useRef` - Store mutable values (timeout IDs, abort controllers)
- `useEffect` - Side effects (auto-scroll)
- State management for messages
- Streaming data handling
- JSON parsing and extraction

**Complex logic:**
- Accumulates streaming content
- Detects JSON responses
- Extracts `answer` field from JSON
- Streams answer character-by-character for typing effect

---

## 🔄 Data Flow

### Fetching Notes List

```
User visits "/" 
  → NotesList component mounts
  → useQuery hook triggers
  → Calls notesApi.getNotes()
  → Fetch request to "/api/notes/?page=1&page_size=10"
  → Backend returns JSON
  → React Query caches response
  → Component re-renders with data
  → Notes displayed in UI
```

### Chat Flow

```
User types question and clicks Send
  → handleSend() called
  → Creates user message in state
  → Calls chatApi.streamChatPost()
  → POST request to "/api/revision/stream"
  → Backend streams SSE response
  → Frontend reads stream chunk by chunk
  → Accumulates content
  → Detects JSON structure
  → Extracts "answer" field
  → Streams answer character-by-character
  → Updates UI in real-time
```

---

## 🛠️ Technologies & Tools

### Core Technologies

1. **React 19** - UI library
2. **TypeScript** - Type-safe JavaScript
3. **Vite** - Build tool and dev server
4. **React Router v7** - Client-side routing
5. **TanStack Query (React Query)** - Server state management

### Why These Choices?

- **Vite**: Fast development server, instant HMR (Hot Module Replacement)
- **React Query**: Automatic caching, refetching, loading states
- **TypeScript**: Catches errors before runtime, better IDE support
- **React Router**: Clean URL structure, browser history support

---

## 🎨 Styling Approach

- **CSS Modules** - Each component has its own CSS file
- **Component-scoped styles** - Styles in `styles/` folder
- **Modern CSS** - Flexbox, CSS variables, transitions

---

## 🚀 Development Workflow

### Running the App

```bash
npm run dev    # Start development server (usually http://localhost:5173)
npm run build  # Build for production
npm run lint   # Check code quality
```

### How Vite Works

1. Serves files during development
2. Proxies `/api/*` requests to `http://localhost:8000` (backend)
3. Hot Module Replacement - Changes appear instantly
4. Bundles code for production

---

## 🔍 Key Patterns Used

### 1. **Container/Presentational Pattern**
- Pages are containers (handle data/logic)
- Components are presentational (display UI)

### 2. **Custom Hooks Pattern**
- `useQuery` for data fetching
- Reusable logic encapsulated

### 3. **Service Layer Pattern**
- API calls separated from components
- Easy to test and maintain

### 4. **Type Safety**
- TypeScript interfaces ensure data consistency
- Catches errors at compile time

---

## 📖 Learning Path

### Beginner Level
1. Understand JavaScript basics
2. Learn React fundamentals (components, props, state)
3. Understand JSX syntax
4. Learn about `fetch()` and async/await

### Intermediate Level
1. React Hooks (`useState`, `useEffect`, `useRef`)
2. React Router basics
3. TypeScript basics
4. Understanding component lifecycle

### Advanced Level
1. React Query / TanStack Query
2. Streaming data handling
3. Advanced TypeScript
4. Performance optimization

---

## 🐛 Common Patterns to Understand

### 1. Conditional Rendering
```typescript
{isLoading ? (
  <div>Loading...</div>
) : error ? (
  <div>Error: {error.message}</div>
) : (
  <div>Data: {data}</div>
)}
```

### 2. Array Mapping
```typescript
{data.pages.map((note) => (
  <div key={note.page_id}>{note.page_title}</div>
))}
```

### 3. Event Handling
```typescript
<button onClick={() => handleClick(id)}>Click</button>
```

### 4. State Updates
```typescript
const [count, setCount] = useState(0);
setCount(count + 1); // or setCount(prev => prev + 1)
```

---

## 🔗 Important Concepts

### React Query (`useQuery`)

```typescript
const { data, isLoading, error } = useQuery({
  queryKey: ['notes', page, pageSize],
  queryFn: () => notesApi.getNotes(page, pageSize),
});
```

- **queryKey**: Unique identifier for cached data
- **queryFn**: Function that fetches data
- Automatically handles loading, error, and success states
- Caches responses for performance

### Streaming Responses

The chat interface handles Server-Sent Events (SSE):
- Data comes in chunks, not all at once
- Need to accumulate chunks
- Parse JSON when complete
- Display with typing effect

---

## 📝 Next Steps for Learning

1. **Read React Documentation**: https://react.dev
2. **TypeScript Handbook**: https://www.typescriptlang.org/docs/
3. **React Query Docs**: https://tanstack.com/query
4. **React Router Docs**: https://reactrouter.com

---

## 💡 Tips for Understanding This Codebase

1. **Start with `main.tsx`** - See how the app initializes
2. **Follow the routes** - Understand the page flow
3. **Trace data flow** - See how data moves from API → Component → UI
4. **Read TypeScript types** - They document what data looks like
5. **Use browser DevTools** - Inspect network requests, React components
6. **Add console.logs** - See what's happening at each step

---

## 🎯 Summary

This is a modern React application that:
- Uses TypeScript for type safety
- Fetches data from a FastAPI backend
- Displays notes in a list and detail view
- Provides a chat interface with streaming responses
- Uses React Query for efficient data management
- Implements client-side routing

The code follows React best practices and modern JavaScript/TypeScript patterns.
