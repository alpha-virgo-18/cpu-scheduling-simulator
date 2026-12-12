// Runs after `vite build`: writes one HTML file per page with that page's title,
// description, canonical URL and Open Graph / Twitter tags, so link previews and crawlers
// that do not run JavaScript see the right metadata. Vercel serves dist/features.html at
// /features (cleanUrls) and dist/404.html, with status 404, for unknown paths.
import { readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { pageMeta, site, softwareJsonLd } from '../src/data/site.js';

const here = path.dirname(fileURLToPath(import.meta.url));
const dist = path.resolve(here, '..', 'dist');
const PLACEHOLDER = 'https://cpu-scheduling-simulator.vercel.app';

const escapeAttr = (value) =>
  value.replaceAll('&', '&amp;').replaceAll('"', '&quot;').replaceAll('<', '&lt;');
const escapeText = (value) => value.replaceAll('&', '&amp;').replaceAll('<', '&lt;');

function setMeta(html, attr, key, value) {
  const pattern = new RegExp(`(<meta\\s[^>]*${attr}="${key}"[^>]*content=")[^"]*(")`, 's');
  if (!pattern.test(html)) throw new Error(`Missing <meta ${attr}="${key}"> in index.html`);
  return html.replace(pattern, `$1${escapeAttr(value)}$2`);
}

const template = (await readFile(path.join(dist, 'index.html'), 'utf8')).replaceAll(
  PLACEHOLDER,
  site.url,
);

let written = 0;
for (const [route, meta] of Object.entries(pageMeta)) {
  const url = route === '/' ? `${site.url}/` : `${site.url}${route}`;
  let html = template
    .replace(
      /<title[^>]*>[^<]*<\/title>/,
      `<title data-static-meta>${escapeText(meta.title)}</title>`,
    )
    .replace(/(<link data-static-meta rel="canonical" href=")[^"]*(")/, `$1${escapeAttr(url)}$2`);
  html = setMeta(html, 'name', 'description', meta.description);
  html = setMeta(html, 'property', 'og:title', meta.title);
  html = setMeta(html, 'property', 'og:description', meta.description);
  html = setMeta(html, 'property', 'og:url', url);
  html = setMeta(html, 'name', 'twitter:title', meta.title);
  html = setMeta(html, 'name', 'twitter:description', meta.description);
  if (route === '/') {
    const jsonLd = JSON.stringify(softwareJsonLd()).replaceAll('<', '\\u003c');
    html = html.replace(
      '</head>',
      `  <script data-static-meta type="application/ld+json">${jsonLd}</script>\n  </head>`,
    );
  }
  const file = route === '/' ? 'index.html' : `${route.slice(1)}.html`;
  await writeFile(path.join(dist, file), html);
  written += 1;
}

// 404.html: Vercel serves it with status 404 for unknown paths; the app then shows its
// own "page not found" screen. Not indexed.
{
  const notFound = template
    .replace(
      /<title[^>]*>[^<]*<\/title>/,
      '<title data-static-meta>Page not found — CPU Scheduling Simulator</title>',
    )
    .replace(/\s*<link data-static-meta rel="canonical"[^>]*>/, '')
    .replace('</head>', '  <meta name="robots" content="noindex" />\n  </head>');
  await writeFile(path.join(dist, '404.html'), notFound);
}

// robots.txt and sitemap.xml live in public/; make sure they point at the same site URL.
for (const file of ['robots.txt', 'sitemap.xml']) {
  const text = await readFile(path.join(dist, file), 'utf8');
  if (!text.includes(site.url)) {
    throw new Error(`${file} does not mention ${site.url}; update public/${file}.`);
  }
}
const sitemap = await readFile(path.join(dist, 'sitemap.xml'), 'utf8');
for (const route of Object.keys(pageMeta)) {
  const loc = route === '/' ? `${site.url}/` : `${site.url}${route}`;
  if (!sitemap.includes(`<loc>${loc}</loc>`)) throw new Error(`sitemap.xml is missing ${loc}`);
}

console.log(`prerender-meta: wrote metadata for ${written} pages (${site.url}).`);
