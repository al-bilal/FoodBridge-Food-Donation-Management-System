import { describe, expect, it } from 'vitest';
import {
  hasErrors,
  passwordError,
  quantityError,
  validateDonation,
  validateRegistration,
  type DonationForm,
  type RegistrationForm,
} from './validation';

const limits = {
  food_name_min: 2,
  food_name_max: 80,
  quantity_min: 1,
  quantity_max: 10000,
  listing_days_ahead_max: 30,
  shelf_life_days_max: 730,
  description_max: 500,
  pickup_address_max: 160,
};

const donation: DonationForm = {
  food_name: 'Vegetable Pulao',
  category: 'prepared_meals',
  unit: 'meals',
  quantity: '30',
  donation_date: '2026-06-01',
  expiry_date: '2026-06-02',
  description: '',
  pickup_address: '',
};

const registration: RegistrationForm = {
  role: 'donor',
  name: 'Test Kitchen',
  email: 'kitchen@example.com',
  password: 'Harvest-2026',
  confirm: 'Harvest-2026',
  phone: '0300 1234567',
  city: 'Lahore',
  address: '',
  donor_type: 'individual',
  registration_number: '',
};

describe('quantities', () => {
  it.each(['', '0', '-3', '2.5', 'ten', '31'])('rejects %j when 30 are available', (value) => {
    expect(quantityError(value, 30)).toBeTruthy();
  });

  it('accepts a whole number within what is available', () => {
    expect(quantityError('30', 30)).toBeFalsy();
  });
});

describe('donation form', () => {
  const today = '2026-06-01';

  it('accepts a complete donation', () => {
    expect(hasErrors(validateDonation(donation, today, limits))).toBe(false);
  });

  it('rejects an expiry date in the past', () => {
    const errors = validateDonation({ ...donation, expiry_date: '2026-05-31' }, today, limits);
    expect(errors.expiry_date).toBeTruthy();
  });

  it('reports every missing field at once', () => {
    const errors = validateDonation(
      { ...donation, food_name: '', category: '', quantity: '' },
      today,
      limits,
    );
    expect(Object.keys(errors)).toEqual(
      expect.arrayContaining(['food_name', 'category', 'quantity']),
    );
  });
});

describe('registration form', () => {
  it('accepts a donor without a registration number', () => {
    expect(hasErrors(validateRegistration(registration))).toBe(false);
  });

  it('requires a registration number from charities', () => {
    const errors = validateRegistration({ ...registration, role: 'charity' });
    expect(errors.registration_number).toBeTruthy();
  });

  it('checks that the passwords match', () => {
    const errors = validateRegistration({ ...registration, confirm: 'different-1' });
    expect(errors.confirm).toBe('The passwords do not match.');
  });

  it.each(['short1', 'onlyletters', '1234567890'])('rejects the weak password %j', (password) => {
    expect(passwordError(password)).toBeTruthy();
  });
});
