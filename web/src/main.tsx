import '@fontsource/sansita-swashed/700.css';
import '@fontsource-variable/familjen-grotesk';
import '@fontsource/anton/400.css';
import '@fontsource/rye/400.css';
import '@fontsource/jolly-lodger/400.css';
import '@fontsource/baloo-2/800.css';
import '@fontsource/oxanium/700.css';
import '@fontsource/limelight/400.css';
import '@fontsource/cormorant/600-italic.css';
import '@fontsource/bagel-fat-one/400.css';
import '@fontsource/big-shoulders-display/800.css';
import '@fontsource/newsreader/700.css';
import '@fontsource/racing-sans-one/400.css';
import './styles/base.css';
import './styles/garden.css';
import './styles/lettering.css';
import './styles/board.css';
import './styles/screens.css';
import './styles/reveal.css';
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { App } from './App';
import { ErrorBoundary } from './components/ErrorBoundary';

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <ErrorBoundary>
      <App />
    </ErrorBoundary>
  </StrictMode>,
);
