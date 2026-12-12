import { lazy } from 'react';
import Home from './pages/Home.jsx';

// The home page loads with the app shell; the other pages load on first visit.
const Features = lazy(() => import('./pages/Features.jsx'));
const Download = lazy(() => import('./pages/Download.jsx'));
const Guide = lazy(() => import('./pages/Guide.jsx'));
const Faq = lazy(() => import('./pages/Faq.jsx'));
const Changelog = lazy(() => import('./pages/Changelog.jsx'));
const Developer = lazy(() => import('./pages/Developer.jsx'));
const Privacy = lazy(() => import('./pages/Privacy.jsx'));
const Security = lazy(() => import('./pages/Security.jsx'));
const License = lazy(() => import('./pages/License.jsx'));
const NotFound = lazy(() => import('./pages/NotFound.jsx'));

export const routes = [
  { path: '/', Component: Home },
  { path: '/features', Component: Features },
  { path: '/download', Component: Download },
  { path: '/guide', Component: Guide },
  { path: '/faq', Component: Faq },
  { path: '/changelog', Component: Changelog },
  { path: '/developer', Component: Developer },
  { path: '/privacy', Component: Privacy },
  { path: '/security', Component: Security },
  { path: '/license', Component: License },
];

export { NotFound };
