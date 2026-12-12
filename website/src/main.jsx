import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import App from './App.jsx';
import './styles/global.css';

// The static HTML carries a title, description and canonical link for crawlers that do not
// run JavaScript. React renders its own per-page tags, so the static ones are removed here
// to avoid duplicates.
document.querySelectorAll('[data-static-meta]').forEach((node) => node.remove());

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </StrictMode>,
);
