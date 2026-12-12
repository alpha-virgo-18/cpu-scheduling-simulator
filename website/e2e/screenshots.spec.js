import { test } from '@playwright/test';
import { ROUTES, loadAllImages } from './helpers.js';

// Full-page screenshots of every page at 360 px and 1440 px, light and dark, for review.
// Written to e2e/screenshots/ (ignored by Git).
const SIZES = [
  { name: 'mobile', width: 360, height: 780 },
  { name: 'desktop', width: 1440, height: 900 },
];

for (const size of SIZES) {
  for (const theme of ['light', 'dark']) {
    test(`screenshots ${size.name} ${theme}`, async ({ page }) => {
      test.setTimeout(180_000);
      await page.setViewportSize({ width: size.width, height: size.height });
      await page.emulateMedia({ colorScheme: theme, reducedMotion: 'reduce' });
      for (const route of ROUTES) {
        await page.goto(route.path);
        await page.waitForLoadState('networkidle');
        await loadAllImages(page);
        const name = route.path === '/' ? 'home' : route.path.slice(1);
        await page.screenshot({
          path: `e2e/screenshots/${size.name}-${theme}-${name}.png`,
          fullPage: true,
        });
      }
    });
  }
}
