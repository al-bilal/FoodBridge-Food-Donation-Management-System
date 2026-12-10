// Visits every screen at three sizes, checks the layout and saves screenshots.
import { expect, type Page } from '@playwright/test';
import { demo, expectNoSideScroll, signIn, test } from './helpers';

const sizes = {
  desktop: { width: 1440, height: 900 },
  tablet: { width: 820, height: 1180 },
  mobile: { width: 390, height: 844 },
};
// All captures are local output; a chosen few are kept in docs/screenshots.
const folder = 'screenshots';

async function capture(page: Page, size: string, name: string) {
  await expect(page.locator('h1').first()).toBeAttached();
  await expect(page.locator('.skeleton')).toHaveCount(0);
  await page.evaluate(() => document.fonts.ready);
  await expectNoSideScroll(page);
  await page.screenshot({ path: `${folder}/${size}-${name}.png`, fullPage: true });
}

/** Follow the first record link on a list page, to reach a detail screen. */
async function openFirst(page: Page, list: string, link: string) {
  await page.goto(list);
  await page.locator(link).first().click();
  await expect(page.locator('.skeleton')).toHaveCount(0);
}

for (const [size, viewport] of Object.entries(sizes)) {
  test.describe(size, () => {
    test.use({ viewport });

    test('public screens', async ({ page }) => {
      for (const [path, name] of [
        ['/', 'landing'],
        ['/about', 'about'],
        ['/how-it-works', 'how-it-works'],
        ['/login', 'login'],
        ['/register', 'register'],
      ] as const) {
        await page.goto(path);
        await capture(page, size, name);
      }
    });

    test('donor screens', async ({ page }) => {
      await signIn(page, demo.donor);
      await capture(page, size, 'donor-dashboard');
      await page.goto('/donor/donations');
      await capture(page, size, 'donor-donations');
      await openFirst(page, '/donor/donations', 'a.table-primary');
      await capture(page, size, 'donor-donation-detail');
      await page.goto('/donor/donations/new');
      await capture(page, size, 'donor-new-donation');
      await page.goto('/donor/requests');
      await capture(page, size, 'donor-requests');
      await page.goto('/donor/history');
      await capture(page, size, 'donor-history');
    });

    test('charity screens', async ({ page }) => {
      await signIn(page, demo.charity);
      await capture(page, size, 'charity-dashboard');
      await page.goto('/charity/browse');
      await capture(page, size, 'charity-browse');
      await openFirst(page, '/charity/browse', 'a.food-card');
      await capture(page, size, 'charity-donation-detail');
      await page.goto('/charity/requests');
      await capture(page, size, 'charity-requests');
      await openFirst(page, '/charity/history', 'a.table-primary');
      await capture(page, size, 'charity-request-detail');
      await page.goto('/account');
      await capture(page, size, 'account');
    });

    test('administrator screens', async ({ page }) => {
      await signIn(page, demo.admin);
      await capture(page, size, 'admin-dashboard');
      await page.goto('/admin/requests');
      await capture(page, size, 'admin-requests');
      await page.goto('/admin/donations');
      await capture(page, size, 'admin-donations');
      await openFirst(page, '/admin/donations', 'a.table-primary');
      await capture(page, size, 'admin-donation-detail');
      await page.goto('/admin/users');
      await capture(page, size, 'admin-users');
      await page.goto('/admin/reports');
      await capture(page, size, 'admin-reports');
    });

    test('menu and confirmation dialog', async ({ page }) => {
      await signIn(page, demo.admin);
      if (size !== 'desktop') {
        await page.getByRole('button', { name: 'Open menu' }).click();
        await expect(page.getByRole('link', { name: 'Reports', exact: true })).toBeVisible();
        await page.waitForTimeout(250);
        await page.screenshot({ path: `${folder}/${size}-menu.png` });
        await page.getByRole('link', { name: 'Requests', exact: true }).click();
      } else {
        await page.goto('/admin/requests');
      }
      await page.getByRole('button', { name: 'Reject', exact: true }).first().click();
      await expect(page.getByRole('dialog')).toBeVisible();
      await page.screenshot({ path: `${folder}/${size}-dialog.png` });
      await page.keyboard.press('Escape');
      await expect(page.getByRole('dialog')).toHaveCount(0);
    });
  });
}
