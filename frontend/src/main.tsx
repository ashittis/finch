import { StrictMode, useEffect } from 'react';
import { createRoot } from 'react-dom/client';
import App from './app/App';
import './styles/index.css';

function AppWithLoader() {
  useEffect(() => {
    // Remove loader once app is mounted
    const loader = document.getElementById('root-loader');
    if (loader) {
      loader.style.opacity = '0';
      loader.style.transition = 'opacity 300ms ease-out';
      setTimeout(() => {
        loader.remove();
      }, 300);
    }
  }, []);

  return <App />;
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <AppWithLoader />
  </StrictMode>
);