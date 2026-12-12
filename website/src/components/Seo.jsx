import { useLocation } from 'react-router-dom';
import { pageMeta, site } from '../data/site.js';

/**
 * Per-page <title>, description and canonical URL as React 19 metadata tags
 * (React hoists them into <head>). Open Graph tags are written into each page's static
 * HTML at build time (scripts/prerender-meta.mjs) for link previews.
 */
export default function Seo({ title, description, path, noindex = false }) {
  const location = useLocation();
  const key = path ?? location.pathname;
  const meta = pageMeta[key] ?? {};
  const pageTitle = title ?? meta.title;
  const pageDescription = description ?? meta.description;
  const canonical = `${site.url}${key === '/' ? '/' : key}`;
  return (
    <>
      {pageTitle && <title>{pageTitle}</title>}
      {pageDescription && <meta name="description" content={pageDescription} />}
      {!noindex && <link rel="canonical" href={canonical} />}
      {noindex && <meta name="robots" content="noindex" />}
    </>
  );
}
