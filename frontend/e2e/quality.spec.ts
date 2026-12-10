// Whole-site checks: no dead ends, a graceful session expiry, and the production
// security policy.
import { expect, test as plain, type Page } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { demo, signIn, test } from './helpers';

/** Visit every internal page reachable by links from the start pages. */
async function crawl(page: Page, start: string) {
  const queue = [start];
  const seen = new Set<string>();
  const perSection = new Map<string, number>();
  while (queue.length) {
    const path = queue.shift() as string;
    if (seen.has(path)) continue;
    seen.add(path);
    await page.goto(path);
    await expect(page.locator('h1').first()).toBeAttached();
    await expect(page.locator('.skeleton')).toHaveCount(0);
    await expect(page.getByText('This page does not exist'), path).toHaveCount(0);
    await expect(page.getByText('We could not load this'), path).toHaveCount(0);
    await expect(page.getByText('Not available', { exact: true }), path).toHaveCount(0);
    const links = await page
      .locator('a[href^="/"]:not([download])')
      .evaluateAll((anchors) => anchors.map((a) => a.getAttribute('href') as string));
    for (const link of links) {
      if (seen.has(link) || queue.includes(link)) continue;
      // Sample a few records of each kind rather than every one.
      const section = link.replace(/[A-Z]{3}-[0-9A-F]{8}/, ':id');
      const count = perSection.get(section) ?? 0;
      if (count >= 3) continue;
      perSection.set(section, count + 1);
      queue.push(link);
    }
  }
  return seen.size;
}

test('public links all lead somewhere', async ({ page }) => {
  expect(await crawl(page, '/')).toBeGreaterThanOrEqual(5);
});

for (const [role, account] of Object.entries(demo)) {
  test(`${role} links all lead somewhere`, async ({ page }) => {
    test.setTimeout(120_000);
    await signIn(page, account);
    expect(await crawl(page, account.home)).toBeGreaterThan(8);
  });
}

plain('an expired session returns to sign in', async ({ page, context }) => {
  await signIn(page, demo.donor);
  await context.clearCookies();
  await page.getByRole('link', { name: 'Incoming requests' }).click();
  await expect(page).toHaveURL(/\/login$/);
});

test('the app works under the Content-Security-Policy in vercel.json', async ({ page }) => {
  const config = JSON.parse(readFileSync('../vercel.json', 'utf8')) as {
    headers: { headers: { key: string; value: string }[] }[];
  };
  const policy = config.headers
    .flatMap((rule) => rule.headers)
    .find((header) => header.key === 'Content-Security-Policy')?.value;
  expect(policy).toBeTruthy();
  await page.route('**/*', async (route) => {
    if (route.request().resourceType() !== 'document') return route.continue();
    const response = await route.fetch();
    await route.fulfill({
      response,
      headers: { ...response.headers(), 'content-security-policy': policy as string },
    });
  });
  await signIn(page, demo.admin);
  await page.goto('/admin/reports');
  await expect(page.getByRole('heading', { name: 'Activity by week' })).toBeVisible();
  await expect(page.locator('.bar-fill').first()).toHaveCSS('height', '14px');
});
