// The complete donation journey through the UI, using brand-new accounts.
import { expect, type Page } from '@playwright/test';
import { demo, signIn, signOut, test } from './helpers';

const password = 'Harvest-2026';
const donor = { email: 'e2e.donor@example.com', password, home: '/donor' };
const charity = { email: 'e2e.charity@example.com', password, home: '/charity' };
const rival = { email: 'e2e.rival@example.com', password, home: '/charity' };
const food = 'Lentil Soup Batch';

async function register(page: Page, role: 'donor' | 'charity', name: string, email: string) {
  await page.goto(`/register?role=${role}`);
  const charityRole = role === 'charity';
  await page.getByLabel(charityRole ? 'Organisation name' : 'Name or business name').fill(name);
  if (charityRole) await page.getByLabel('Registration number').fill('PK-LHR-2024-001');
  await page.getByLabel('Email address').fill(email);
  await page.getByLabel('Phone').fill('0300 1234567');
  await page.getByLabel('City').fill('Lahore');
  await page.getByLabel('Password', { exact: true }).fill(password);
  await page.getByLabel('Confirm password').fill(password);
  await page.getByRole('button', { name: 'Create account' }).click();
  await expect(page).toHaveURL(new RegExp(`/${role}$`));
}

async function requestFood(page: Page, quantity: number) {
  await page.getByRole('navigation').getByRole('link', { name: 'Browse food' }).click();
  await page.getByLabel('Search by food, donor or city').fill('Lentil');
  await page.getByRole('link', { name: new RegExp(food) }).click();
  await page.getByLabel('Quantity (meals)').fill(String(quantity));
  await page.getByRole('button', { name: 'Send request' }).click();
  await expect(page.getByText('No food is reserved until')).toBeVisible();
}

/** Open the admin request queue filtered to our food, and return one row. */
async function requestRow(page: Page, who: string, status = '') {
  await page.goto(`/admin/requests?q=Lentil${status ? `&status=${status}` : ''}`);
  return page.getByRole('row').filter({ hasText: who });
}

test.describe.configure({ mode: 'serial' });

test('registration validates input before creating accounts', async ({ page }) => {
  await page.goto('/register');
  await page.getByRole('button', { name: 'Create account' }).click();
  await expect(page.getByText('Enter your name.')).toBeVisible();
  await expect(page.getByText('Enter a valid email address.')).toBeVisible();

  await register(page, 'donor', 'E2E Kitchen', donor.email);
  await expect(
    page.getByText('You have no open donations').or(page.getByText('No requests yet')),
  ).toBeVisible();
  await signOut(page);
  await register(page, 'charity', 'E2E Shelter', charity.email);
  await signOut(page);
  await register(page, 'charity', 'E2E Rival Trust', rival.email);
});

test('a donor creates, edits and deletes donations', async ({ page }) => {
  await signIn(page, donor);
  await page.getByRole('link', { name: 'New donation' }).first().click();
  await page.getByRole('button', { name: 'List donation' }).click();
  await expect(page.getByText(/Choose a category|category/i).first()).toBeVisible();

  await page.getByLabel('Food name').fill(food);
  await page.getByLabel('Category').selectOption({ index: 1 });
  await page.getByLabel('Quantity').fill('28');
  await page.getByRole('button', { name: 'List donation' }).click();
  await expect(page.getByRole('heading', { name: food })).toBeVisible();

  await page.getByRole('link', { name: 'Edit' }).click();
  await page.getByLabel('Quantity').fill('30');
  await page.getByRole('button', { name: 'Save changes' }).click();
  await expect(page.getByText('30 meals still available')).toBeVisible();

  await page.getByRole('link', { name: 'New donation' }).first().click();
  await page.getByLabel('Food name').fill('Mistaken Listing');
  await page.getByLabel('Category').selectOption({ index: 1 });
  await page.getByLabel('Quantity').fill('3');
  await page.getByRole('button', { name: 'List donation' }).click();
  await page.getByRole('button', { name: 'Delete' }).click();
  await page.getByRole('button', { name: 'Delete donation' }).click();
  await expect(page).toHaveURL(/\/donor\/donations$/);
  await expect(page.getByRole('link', { name: food })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Mistaken Listing' })).toHaveCount(0);
});

test('two charities request part of the donation', async ({ page }) => {
  await signIn(page, charity);
  await page.getByRole('navigation').getByRole('link', { name: 'Browse food' }).click();
  await page.getByLabel('Search by food, donor or city').fill('zzzz-nothing');
  await expect(page.getByText('Nothing matches your search')).toBeVisible();
  await page.getByRole('button', { name: 'Clear filters' }).click();
  await expect(page.getByLabel('Search by food, donor or city')).toHaveValue('');

  await page.getByRole('navigation').getByRole('link', { name: 'Browse food' }).click();
  await page.getByLabel('Search by food, donor or city').fill('Lentil');
  await page.getByRole('link', { name: new RegExp(food) }).click();
  await page.getByLabel('Quantity (meals)').fill('31');
  await page.getByRole('button', { name: 'Send request' }).click();
  await expect(page.getByLabel('Quantity (meals)')).toHaveAttribute('aria-invalid', 'true');
  await requestFood(page, 10);
  await signOut(page);

  await signIn(page, rival);
  await requestFood(page, 15);
});

test('an administrator approves, completes and rejects', async ({ page }) => {
  await signIn(page, demo.admin);

  for (const who of ['E2E Shelter', 'E2E Rival Trust']) {
    const row = await requestRow(page, who);
    await row.getByRole('button', { name: 'Approve' }).click();
    await page.getByRole('button', { name: 'Approve request' }).click();
    await expect(row.getByText('Approved', { exact: true })).toBeVisible();
    await expect(row.getByRole('button', { name: 'Approve' })).toHaveCount(0);
  }

  // 30 meals, 10 + 15 approved: exactly 5 remain.
  await page.getByRole('link', { name: 'Donations', exact: true }).click();
  await page.getByLabel('Search by food or donor').fill('Lentil');
  await expect(page.getByRole('row').filter({ hasText: food })).toContainText('5 of 30 meals');

  const row = await requestRow(page, 'E2E Shelter');
  await row.getByRole('button', { name: 'Mark completed' }).click();
  await page.getByRole('dialog').getByRole('button', { name: 'Mark completed' }).click();
  await expect(row.getByText('Completed', { exact: true })).toBeVisible();
});

test('a rejection needs a reason, which the charity sees', async ({ page }) => {
  await signIn(page, charity);
  await requestFood(page, 5);
  await signOut(page);

  await signIn(page, demo.admin);
  const row = await requestRow(page, 'E2E Shelter', 'pending');
  await row.getByRole('button', { name: 'Reject' }).click();
  await page.getByRole('button', { name: 'Reject request' }).click();
  await expect(page.getByText('Give a reason of at least 3 characters.')).toBeVisible();
  await page.getByLabel('Reason for rejection').fill('Please collect your first share first.');
  await page.getByRole('button', { name: 'Reject request' }).click();
  await expect(page.getByText('Request rejected.')).toBeVisible();
  // The decided request leaves the "pending" view.
  await expect(row).toHaveCount(0);
  await signOut(page);

  await signIn(page, charity);
  await page.getByRole('link', { name: 'History' }).click();
  await page.getByRole('row').filter({ hasText: 'Rejected' }).getByRole('link').click();
  await expect(page.getByRole('alert')).toContainText('Please collect your first share first.');

  // The approved share shows who to collect from; the history keeps the completed one.
  await page.getByRole('link', { name: 'History' }).click();
  await page.getByRole('row').filter({ hasText: 'Completed' }).getByRole('link').click();
  await expect(page.getByRole('heading', { name: 'Collect from' })).toBeVisible();
});

test('the donor sees the requests and can withdraw what is left', async ({ page }) => {
  await signIn(page, donor);
  await page.getByRole('link', { name: 'Incoming requests' }).click();
  await expect(page.getByRole('row').filter({ hasText: 'E2E Rival Trust' })).toContainText(
    'Approved',
  );
  await page.getByRole('link', { name: 'My donations' }).click();
  await expect(page.getByRole('heading', { name: 'My donations' })).toBeVisible();
  await page.getByRole('link', { name: food }).click();
  await expect(page.getByRole('link', { name: 'Edit' })).toHaveCount(0);
  await page.getByRole('button', { name: 'Mark as expired' }).click();
  await page.getByLabel('Why is this food no longer available?').fill('Kitchen closed early.');
  await page.getByRole('dialog').getByRole('button', { name: 'Mark as expired' }).click();
  await expect(page.getByText('This food was withdrawn: Kitchen closed early.')).toBeVisible();
  await page.getByRole('link', { name: 'History' }).click();
  await expect(page.getByRole('heading', { name: 'Donation history' })).toBeVisible();
  await expect(page.getByRole('link', { name: food })).toBeVisible();
});

test('a new user can update their profile and password', async ({ page }) => {
  await signIn(page, donor);
  await page.getByRole('link', { name: 'Account' }).click();
  await page.getByLabel('City').fill('Karachi');
  await page.getByRole('button', { name: 'Save profile' }).click();
  await expect(page.getByText('Profile saved.')).toBeVisible();

  await page.getByLabel('Current password').fill(password);
  await page.getByLabel('New password', { exact: true }).fill('Orchard-2027');
  await page.getByLabel('Confirm new password').fill('Orchard-2027');
  await page.getByRole('button', { name: 'Change password' }).click();
  await expect(page.getByText('Password changed.')).toBeVisible();
  await signOut(page);
  await signIn(page, { ...donor, password: 'Orchard-2027' });
});
