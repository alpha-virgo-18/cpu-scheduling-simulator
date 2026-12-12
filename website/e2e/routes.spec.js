import { expect, test } from '@playwright/test';
import { ROUTES, expectHeading, watchPage } from './helpers.js';

for (const route of ROUTES) {
  test(`${route.path} renders without errors`, async ({ page }) => {
    const problems = watchPage(page);
    await page.goto(route.path);
    await expectHeading(page, route.h1);
    await expect(page).toHaveTitle(/CPU Scheduling Simulator/);
    // Exactly one of each metadata tag after React has rendered the page.
    await expect(page.locator('head title')).toHaveCount(1);
    await expect(page.locator('head meta[name="description"]')).toHaveCount(1);
    await expect(page.locator('head link[rel="canonical"]')).toHaveCount(1);
    await expect(page.getByRole('contentinfo')).toContainText('does not read, control or change');
    await page.waitForLoadState('networkidle');
    expect(problems).toEqual([]);
  });
}

test('unknown paths show the 404 page with links home and to the download', async ({ page }) => {
  const problems = watchPage(page);
  await page.goto('/no-such-page');
  await expectHeading(page, 'This page does not exist');
  await expect(page.locator('meta[name="robots"]')).toHaveAttribute('content', 'noindex');
  await page.getByRole('link', { name: 'Go to the home page' }).click();
  await expectHeading(page, 'CPU Scheduling Simulator');
  await page.goto('/no-such-page');
  await page.getByRole('link', { name: 'Download the app' }).click();
  await expectHeading(page, 'Download CPU Scheduling Simulator');
  expect(problems).toEqual([]);
});

test('the honesty notice is on the home page, the download page and the footer', async ({
  page,
}) => {
  for (const path of ['/', '/download']) {
    await page.goto(path);
    await expect(page.getByTestId('honesty-notice')).toContainText(
      'does not read, control or change the Windows scheduler',
    );
    await expect(page.getByTestId('footer-honesty')).toContainText('educational simulation');
  }
});

test('route changes scroll to the top and anchors scroll to their section', async ({ page }) => {
  await page.goto('/');
  await page.mouse.wheel(0, 3000);
  await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'FAQ' }).click();
  await expectHeading(page, 'Frequently asked questions');
  await expect.poll(() => page.evaluate(() => window.scrollY)).toBe(0);

  await page.goto('/download#verify');
  await expect(page.locator('#verify')).toBeInViewport();
});

test('skip link moves focus to the main content', async ({ page }) => {
  await page.goto('/features');
  await page.keyboard.press('Tab');
  const skip = page.getByRole('link', { name: 'Skip to content' });
  await expect(skip).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.locator('#main')).toBeFocused();
});
