import { expect } from '@playwright/test';

export const ROUTES = [
  { path: '/', h1: 'CPU Scheduling Simulator' },
  { path: '/features', h1: 'Everything the simulator can do' },
  { path: '/download', h1: 'Download CPU Scheduling Simulator' },
  { path: '/guide', h1: 'Getting started' },
  { path: '/faq', h1: 'Frequently asked questions' },
  { path: '/changelog', h1: 'Release notes' },
  { path: '/developer', h1: 'Who built it' },
  { path: '/privacy', h1: 'Privacy policy' },
  { path: '/security', h1: 'Security' },
  { path: '/license', h1: 'MIT License' },
];

export const RELEASE_ASSET =
  'https://github.com/alpha-virgo-18/cpu-scheduling-simulator/releases/download/v1.0.0/CPU_Scheduling_Simulator_Setup_1.0.0.exe';

/** Collects console errors, page errors and any request that leaves this site. */
export function watchPage(page) {
  const problems = [];
  page.on('console', (msg) => {
    if (msg.type() === 'error' || msg.type() === 'warning') {
      problems.push(`console.${msg.type()}: ${msg.text()}`);
    }
  });
  page.on('pageerror', (error) => problems.push(`pageerror: ${error.message}`));
  page.on('request', (request) => {
    const url = new URL(request.url());
    if (!['localhost', '127.0.0.1'].includes(url.hostname) && url.protocol !== 'data:') {
      problems.push(`external request: ${request.url()}`);
    }
  });
  return problems;
}

/** Makes lazy images load and waits for them, so full-page screenshots are complete. */
export async function loadAllImages(page) {
  await page.evaluate(async () => {
    const images = [...document.images];
    images.forEach((img) => {
      img.loading = 'eager';
    });
    await Promise.all(images.map((img) => img.decode().catch(() => null)));
  });
}

export async function expectHeading(page, text) {
  await expect(page.getByRole('heading', { level: 1 })).toHaveText(text);
}
