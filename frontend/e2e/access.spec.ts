// Sign-in, role-based navigation and the administrator's tools.
import { expect } from '@playwright/test';
import { demo, signIn, signOut, test } from './helpers';

test('signed-out visitors are sent to sign in and then back', async ({ page }) => {
  await page.goto('/donor/history');
  await expect(page).toHaveURL(/\/login$/);
  await page.getByRole('button', { name: /Sign in as Donor/ }).click();
  await expect(page).toHaveURL(/\/donor\/history$/);
});

test('each role is kept to its own area', async ({ page }) => {
  await signIn(page, demo.donor);
  for (const path of ['/admin', '/charity/browse', '/login', '/register']) {
    await page.goto(path);
    await expect(page).toHaveURL(/\/donor$/);
  }
  await signOut(page);
  await signIn(page, demo.charity);
  await page.goto('/admin/users');
  await expect(page).toHaveURL(/\/charity$/);
  const response = await page.request.get('/api/admin/users');
  expect(response.status()).toBe(403);
});

test('demo accounts cannot be altered', async ({ page }) => {
  await signIn(page, demo.charity);
  await page.getByRole('link', { name: 'Account' }).click();
  await expect(page.getByRole('button', { name: 'Save profile' })).toBeDisabled();
  await expect(page.getByRole('button', { name: 'Change password' })).toBeDisabled();
});

test('unknown pages and records say so', async ({ page }) => {
  await page.goto('/definitely/not-here');
  await expect(page.getByText('This page does not exist')).toBeVisible();
});

test('administrator: users, reports, exports and demo reset', async ({ page }) => {
  await signIn(page, demo.admin);
  await page.getByRole('link', { name: 'Users' }).click();
  await page.getByRole('button', { name: 'Charities' }).click();
  await page.getByRole('row').nth(1).getByRole('link').click();
  await expect(page.getByRole('heading', { name: 'Requests made' })).toBeVisible();

  await page.getByRole('link', { name: 'Reports' }).click();
  await expect(page.getByRole('heading', { name: 'Activity by week' })).toBeVisible();
  await page.getByRole('img', { name: /Weekly activity/ }).hover();
  await expect(page.locator('.chart-tooltip')).toBeVisible();
  await page.getByText('Show as a table').click();

  for (const name of ['Donations CSV', 'Requests CSV', 'Users CSV']) {
    const download = page.waitForEvent('download');
    await page.getByRole('link', { name }).click();
    expect((await download).suggestedFilename()).toMatch(/\.csv$/);
  }

  await page.getByRole('button', { name: 'Reset demo data' }).click();
  await page.getByRole('button', { name: 'Reset data' }).click();
  await expect(page.getByText(/Demo data restored/)).toBeVisible();
  await page.getByRole('link', { name: 'Dashboard' }).click();
  await expect(page.getByRole('heading', { name: 'Requests awaiting review' })).toBeVisible();
});
