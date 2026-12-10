import { expect, test as base, type Page } from '@playwright/test';

/** Every test fails if the browser logs an error or the app returns a 5xx. */
export const test = base.extend<{ consoleGuard: void }>({
  consoleGuard: [
    async ({ page }, use) => {
      const problems: string[] = [];
      watch(page, problems);
      await use();
      expect(problems, 'browser console errors').toEqual([]);
    },
    { auto: true },
  ],
});

export function watch(page: Page, problems: string[], allow: RegExp[] = []) {
  page.on('console', (message) => {
    if (message.type() !== 'error' && message.type() !== 'warning') return;
    const text = `${message.text()} ${message.location().url}`;
    if (!allow.some((pattern) => pattern.test(text))) problems.push(text);
  });
  page.on('pageerror', (error) => problems.push(error.message));
}

export const demo = {
  donor: { email: 'donor@foodbridge.demo', password: 'Demo@1234', home: '/donor' },
  charity: { email: 'charity@foodbridge.demo', password: 'Demo@1234', home: '/charity' },
  admin: { email: 'admin@foodbridge.demo', password: 'Admin@1234', home: '/admin' },
};

export async function signIn(
  page: Page,
  account: { email: string; password: string; home: string },
) {
  await page.goto('/login');
  await page.getByLabel('Email address').fill(account.email);
  await page.getByLabel('Password', { exact: true }).fill(account.password);
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(page).toHaveURL(new RegExp(`${account.home}$`));
}

export async function signOut(page: Page) {
  await page.getByRole('button', { name: 'Sign out' }).click();
  await expect(page.getByRole('link', { name: 'Sign in' }).first()).toBeVisible();
}

export async function expectNoSideScroll(page: Page) {
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow, `horizontal overflow on ${page.url()}`).toBeLessThanOrEqual(0);
}
