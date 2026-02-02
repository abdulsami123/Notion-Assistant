import { BrowserRouter, Routes, Route } from 'react-router-dom';
import NotesList from './pages/NotesList';
import NoteDetail from './pages/NoteDetail';
import Chat from './pages/Chat';
import './App.css';

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<NotesList />} />
        <Route path="/notes/:pageId" element={<NoteDetail />} />
        <Route path="/notes/:pageId/chat" element={<Chat />} />
        <Route path="/notes/:pageId/revision" element={<Chat />} />
      </Routes>
    </BrowserRouter>
  );
}

export default App;
