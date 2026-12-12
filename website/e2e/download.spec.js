import { expect, test } from '@playwright/test';
import { RELEASE_ASSET, watchPage } from './helpers.js';

const WINDOWS_UA =
  'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36';
const MAC_UA =
  'Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Safari/605.1.15';

test.describe('on Windows', () => {
  test.use({ userAgent: WINDOWS_UA });

  test('the download buttons point at the release asset', async ({ page }) => {
    for (const path of ['/', '/download', '/features']) {
      await page.goto(path);
      const buttons = page.getByTestId('download-button');
      await expect(buttons.first()).toBeVisible();
      for (const button of await buttons.all()) {
        await expect(button).toHaveAttribute('href', RELEASE_ASSET);
        await expect(button).toHaveAttribute('data-platform', 'windows');
        await expect(button).toHaveClass(/btn-primary/);
      }
    }
  });

  test('clicking starts the download and shows the next steps', async ({ page }) => {
    const problems = watchPage(page);
    // Do not download 65 MB in a test: answer the GitHub request with "no content".
    await page.route('https://github.com/**', (route) => route.fulfill({ status: 204 }));
    await page.goto('/download');
    await page.getByTestId('download-button').click();
    const panel = page.getByTestId('download-started');
    await expect(panel).toContainText('Your download has started');
    await expect(panel).toContainText('More info');
    await expect(panel.getByRole('link', { name: /download it again/ })).toHaveAttribute(
      'href',
      RELEASE_ASSET,
    );
    expect(problems.filter((p) => !p.startsWith('external request: https://github.com/'))).toEqual(
      [],
    );
  });

  test('a download from the home page shows a floating panel', async ({ page }) => {
    await page.route('https://github.com/**', (route) => route.fulfill({ status: 204 }));
    await page.goto('/');
    await page.getByTestId('download-button').first().click();
    await expect(page.getByTestId('download-started')).toBeVisible();
    await page.getByTestId('download-started').getByRole('button', { name: 'Close' }).click();
    await expect(page.getByTestId('download-started')).toHaveCount(0);
  });

  test('the SHA-256 copy button copies the checksum', async ({ page, context }) => {
    await context.grantPermissions(['clipboard-read', 'clipboard-write']);
    await page.goto('/download');
    const hash = (await page.getByTestId('sha256').textContent()).trim();
    expect(hash).toBe('6CF593999A046D554526957B460E62A52CB3BC6BEA0BC3D3981A5CC43BF3FAAC');
    await page.getByRole('button', { name: 'Copy: SHA-256 checksum' }).click();
    await expect(page.getByRole('button', { name: 'Copy: SHA-256 checksum' })).toContainText(
      'Copied',
    );
    expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(hash);
  });
});

test.describe('on macOS', () => {
  test.use({ userAgent: MAC_UA });

  test('visitors are told it is for Windows and still get the link', async ({ page }) => {
    await page.goto('/download');
    await expect(page.getByTestId('platform-note')).toContainText(
      'Available for Windows 10/11 (64-bit)',
    );
    const button = page.getByTestId('download-button');
    await expect(button).toHaveAttribute('href', RELEASE_ASSET);
    await expect(button).not.toHaveClass(/btn-primary/);
  });
});
