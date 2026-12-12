# CPU Scheduling Simulator — website

The download and product website for **CPU Scheduling Simulator**, a free, open-source
Windows desktop app for learning CPU scheduling. Built with React (JavaScript, no
TypeScript) and Vite, deployed on Vercel. It has no cookies, analytics or third-party
requests, and every font, image and script is served from the site itself.

The installer is **not** part of this site: the Download button links to the GitHub release
asset (`site.js` → `downloadUrl()`).

## Commands

| Command | What it does |
|---|---|
| `npm install` | install the dependencies (Node.js 22 or newer) |
| `npm run dev` | development server at http://localhost:5173 |
| `npm run build` | production build in `dist/` + per-page metadata (`scripts/prerender-meta.mjs`) |
| `npm run preview` | serve `dist/` at http://127.0.0.1:4173 with the same security headers as Vercel |
| `npm run lint` | ESLint, fails on any warning |
| `npm run format` | Prettier |
| `npm run test` | Vitest unit tests (`tests/`) |
| `npm run e2e` | Playwright end-to-end tests (`e2e/`), uses the installed Google Chrome; also writes review screenshots to `e2e/screenshots/` |
| `npm run images` | screenshots → WebP + PNG at 1x/2x in `public/screenshots/`, plus favicon, touch icon and `og-image.png` |

## Updating content

Everything factual lives in **`src/data/site.js`**: release (version, date, size, SHA-256),
repository, requirements, features, FAQ, changelog, developer, links and page metadata.

**A new release:** add it at the top of `releases` and of `changelog` in `site.js`, publish the
installer and its `.sha256` as a GitHub release `v<version>`, and update `lastmod` in
`public/sitemap.xml`.

**The site URL** is `site.url` in `site.js`. The build replaces the placeholder URL in
`index.html` with it; `public/robots.txt` and `public/sitemap.xml` must use the same URL (the
build checks this and stops if they differ).

## Screenshots and the user manual

The screenshots are real captures of the desktop app, made with a demo account
("Demo Student", demo@example.com) and the built-in sample data. From the project folder:

```bat
venv\Scripts\python.exe website\scripts\capture_app_screenshots.py
cd website && npm run images
```

`public/docs/User_Manual.pdf` is built by the app's own manual builder with the same demo
account (`venv\Scripts\python.exe website\scripts\build_manual_copy.py`). Both scripts only
read the app's code; they never change it.

## Structure

```
website/
  index.html  vite.config.js  vercel.json  eslint.config.js  playwright.config.js  .prettierrc
  public/        favicon.svg, og-image.png, robots.txt, sitemap.xml, theme-init.js,
                 docs/User_Manual.pdf, screenshots/
  scripts/       optimize-images.mjs, prerender-meta.mjs, capture_app_screenshots.py,
                 build_manual_copy.py
  src/
    main.jsx  App.jsx  routes.jsx
    data/        site.js (single source of truth), license.js, developer-profile.js
    lib/         theme, download state, platform detection, icon registry
    components/  Navbar Footer DownloadButton DownloadStarted ChecksumBox CopyButton
                 InstallSteps FeatureCard Screenshot ScreenshotGallery Accordion ThemeToggle
                 Section PageHeader Notice Brand TechLogo Seo ScrollToTop
    pages/       Home Features Download Guide Faq Changelog Developer Privacy Security
                 License NotFound
    styles/      tokens.css (design tokens) global.css; CSS Modules next to components
  tests/         Vitest
  e2e/           Playwright
```

## Design

- Colours from the desktop app's own palettes: accent `#257de0`, ink `#14213d`, page
  `#f4f6f9`, white cards; dark theme from the app's dark palette. Follows the system theme,
  with a toggle (saved in local storage, never sent anywhere).
- System fonts only (Segoe UI on Windows). No web fonts.
- The app's real logo (`assets/logo.svg`, `logo-small.svg` for the favicon).
- Technology and social logos are the official marks from the MIT-licensed
  [devicon](https://devicon.dev) set; the trademarks belong to their owners.

## Deployment (Vercel)

Import the GitHub repository in Vercel with **Root Directory `website`**, framework **Vite**,
build command `npm run build`, output `dist` — or run `npx vercel --prod` from `website/`.
`vercel.json` adds the SPA rewrite, clean URLs, long caching for hashed assets and the security
headers (strict Content-Security-Policy, `X-Frame-Options: DENY`, `nosniff`,
`Referrer-Policy`, `Permissions-Policy`, HSTS).

## Licence

MIT, © 2026 Huzaifa Ali — see [`../LICENSE`](../LICENSE).
