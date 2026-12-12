import { expect, test } from '@playwright/test';

test('FAQ questions open and close with Enter and Space', async ({ page }) => {
  await page.goto('/faq');
  const first = page.getByRole('button', { name: 'Does it change the Windows scheduler?' });
  await first.focus();
  await page.keyboard.press('Enter');
  await expect(first).toHaveAttribute('aria-expanded', 'true');
  await expect(
    page.getByRole('region', { name: 'Does it change the Windows scheduler?' }),
  ).toBeVisible();
  await page.keyboard.press('ArrowDown');
  const second = page.getByRole('button', { name: 'Is any of my data uploaded?' });
  await expect(second).toBeFocused();
  await page.keyboard.press('Space');
  await expect(second).toHaveAttribute('aria-expanded', 'true');
  await page.keyboard.press('Space');
  await expect(second).toHaveAttribute('aria-expanded', 'false');
});

test.describe('mobile menu', () => {
  test.use({ viewport: { width: 360, height: 760 } });

  test('traps focus, closes with Esc and returns focus to the menu button', async ({ page }) => {
    await page.goto('/');
    const menuButton = page.getByRole('button', { name: 'Open menu' });
    await menuButton.click();
    const dialog = page.getByRole('dialog', { name: 'Menu' });
    await expect(dialog).toBeVisible();

    // Tab through more items than the menu has: focus must stay inside it.
    for (let i = 0; i < 14; i += 1) {
      await page.keyboard.press('Tab');
      expect(await dialog.evaluate((el) => el.contains(document.activeElement))).toBe(true);
    }
    await page.keyboard.press('Shift+Tab');
    expect(await dialog.evaluate((el) => el.contains(document.activeElement))).toBe(true);

    await page.keyboard.press('Escape');
    await expect(dialog).toHaveCount(0);
    await expect(page.getByRole('button', { name: 'Open menu' })).toBeFocused();
  });

  test('navigates and closes', async ({ page }) => {
    await page.goto('/');
    await page.getByRole('button', { name: 'Open menu' }).click();
    await page
      .getByRole('dialog', { name: 'Menu' })
      .getByRole('link', { name: 'Changelog' })
      .click();
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Release notes');
    await expect(page.getByRole('dialog', { name: 'Menu' })).toHaveCount(0);
  });
});

test('the theme toggle switches and remembers the theme', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'light' });
  await page.goto('/');
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  await page.getByRole('button', { name: 'Switch to dark theme' }).click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await page.reload();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
});

test('the screenshot lightbox opens, moves with the arrow keys and closes with Esc', async ({
  page,
}) => {
  await page.goto('/guide');
  const opener = page.getByRole('button', { name: 'Enlarge screenshot: Dashboard' });
  await opener.click();
  const dialog = page.getByRole('dialog');
  await expect(dialog).toContainText('2 / 13 · Dashboard');
  await page.keyboard.press('ArrowRight');
  await expect(dialog).toContainText('3 / 13 · Process Manager');
  await page.keyboard.press('Escape');
  await expect(dialog).toBeHidden();
  await expect(opener).toBeFocused();
});
