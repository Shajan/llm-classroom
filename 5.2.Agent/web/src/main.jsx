import { createRoot } from 'react-dom/client';
import { MarkdownContext } from '@a2ui/react/v0_9';
import { renderMarkdown } from '@a2ui/markdown-it';
import App from './App.jsx';
import './App.css';

// MarkdownContext lets A2UI's Text components render markdown (bold, links).
createRoot(document.getElementById('root')).render(
  <MarkdownContext.Provider value={renderMarkdown}>
    <App />
  </MarkdownContext.Provider>
);
