import { Suspense } from 'react';
import { Route, Routes, useLocation } from 'react-router-dom';
import DownloadStarted from './components/DownloadStarted.jsx';
import Footer from './components/Footer.jsx';
import Navbar from './components/Navbar.jsx';
import ScrollToTop from './components/ScrollToTop.jsx';
import { DownloadProvider } from './lib/download.jsx';
import { ThemeProvider } from './lib/theme.jsx';
import { NotFound, routes } from './routes.jsx';

function PageFallback() {
  return <div className="page-fallback" aria-busy="true" />;
}

function Shell() {
  const { pathname } = useLocation();
  return (
    <>
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <ScrollToTop />
      <Navbar />
      <main id="main" tabIndex={-1}>
        <Suspense fallback={<PageFallback />}>
          <Routes>
            {routes.map(({ path, Component }) => (
              <Route key={path} path={path} element={<Component />} />
            ))}
            <Route path="*" element={<NotFound />} />
          </Routes>
        </Suspense>
      </main>
      <Footer />
      {pathname !== '/download' && <DownloadStarted variant="floating" />}
    </>
  );
}

export default function App() {
  return (
    <ThemeProvider>
      <DownloadProvider>
        <Shell />
      </DownloadProvider>
    </ThemeProvider>
  );
}
