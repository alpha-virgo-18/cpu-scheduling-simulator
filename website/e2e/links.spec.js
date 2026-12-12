import { expect, test } from '@playwright/test';
import { ROUTES } from './helpers.js';

const KNOWN = new Set(ROUTES.map((r) => r.path));
const FILES = new Set(['/docs/User_Manual.pdf']);

test('every internal link on every page points at a real page, file or section', async ({
  page,
  request,
}) => {
  test.setTimeout(300_000);
  const checked = new Map();
  const target = await page.context().newPage();
  for (const route of ROUTES) {
    await page.goto(route.path);
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
    const hrefs = await page.$$eval('a[href]', (links) => links.map((a) => a.getAttribute('href')));
    for (const href of hrefs) {
      if (/^(https?:|mailto:)/.test(href)) continue;
      const url = new URL(href, `http://127.0.0.1:4173${route.path}`);
      const key = `${url.pathname}${url.hash}`;
      if (checked.has(key)) continue;
      checked.set(key, route.path);

      if (FILES.has(url.pathname)) {
        const response = await request.get(url.pathname);
        expect(response.status(), `${href} on ${route.path}`).toBe(200);
        expect(response.headers()['content-type']).toContain('pdf');
        continue;
      }
      expect(KNOWN.has(url.pathname), `${href} on ${route.path} is not a known page`).toBe(true);
      if (url.hash) {
        await target.goto(`${url.pathname}${url.hash}`);
        await expect(
          target.locator(`[id="${decodeURIComponent(url.hash.slice(1))}"]`),
          `${href} on ${route.path}`,
        ).toHaveCount(1);
      }
    }
  }
  await target.close();
  expect(checked.size).toBeGreaterThan(30);
});

test('external links to profiles open in a new tab safely', async ({ page }) => {
  await page.goto('/developer');
  for (const name of [/^GitHub/, /^LinkedIn/]) {
    const link = page.getByRole('main').getByRole('link', { name });
    await expect(link).toHaveAttribute('target', '_blank');
    await expect(link).toHaveAttribute('rel', 'noopener noreferrer');
  }
  await expect(page.getByRole('main').getByRole('link', { name: /^GitHub/ })).toHaveAttribute(
    'href',
    'https://github.com/alpha-virgo-18',
  );
  await expect(page.getByRole('main').getByRole('link', { name: /^LinkedIn/ })).toHaveAttribute(
    'href',
    'https://www.linkedin.com/in/huzaifaali1/',
  );
});
