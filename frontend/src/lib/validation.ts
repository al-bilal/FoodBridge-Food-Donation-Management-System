// Instant form feedback. The server re-checks every rule and stays authoritative;
// the limits come from GET /api/config so both sides agree.
import type { DonationInput } from '../api/queries';
import { addDays } from './format';

export type Errors<T> = Partial<Record<keyof T, string>>;
export type Limits = Record<string, number>;

const limit = (limits: Limits, key: string, fallback: number) => limits[key] ?? fallback;

export const hasErrors = (errors: object) => Object.keys(errors).length > 0;

export function quantityError(raw: string, max: number): string | undefined {
  if (raw.trim() === '') return 'Enter a quantity.';
  const value = Number(raw);
  if (!Number.isInteger(value)) return 'Quantity must be a whole number.';
  if (value < 1) return 'Quantity must be at least 1.';
  if (value > max) return `Quantity cannot be more than ${max.toLocaleString('en-US')}.`;
  return undefined;
}

export type DonationForm = Omit<DonationInput, 'quantity'> & { quantity: string };

export function validateDonation(
  form: DonationForm,
  today: string,
  limits: Limits,
  original?: DonationForm,
): Errors<DonationForm> {
  const errors: Errors<DonationForm> = {};
  const name = form.food_name.trim();
  if (name.length < limit(limits, 'food_name_min', 2))
    errors.food_name = name ? 'Food name is too short.' : 'Enter the name of the food.';
  if (!form.category) errors.category = 'Choose a category.';
  if (!form.unit) errors.unit = 'Choose a unit.';
  const quantity = quantityError(form.quantity, limit(limits, 'quantity_max', 10000));
  if (quantity) errors.quantity = quantity;

  // Date rules apply to dates the donor is choosing now, not ones left untouched.
  const dateChanged = !original || original.donation_date !== form.donation_date;
  const expiryChanged = !original || original.expiry_date !== form.expiry_date;
  if (!form.donation_date) errors.donation_date = 'Choose the donation date.';
  else if (dateChanged && form.donation_date < today)
    errors.donation_date = 'The donation date cannot be in the past.';
  else if (
    dateChanged &&
    form.donation_date > addDays(today, limit(limits, 'listing_days_ahead_max', 30))
  )
    errors.donation_date = 'Choose a date within the next 30 days.';

  if (!form.expiry_date) errors.expiry_date = 'Choose the expiry date.';
  else if (expiryChanged && form.expiry_date < today)
    errors.expiry_date = 'This food would already be expired.';
  else if (form.donation_date && form.expiry_date < form.donation_date)
    errors.expiry_date = 'Expiry cannot be before the donation date.';
  return errors;
}

export interface RegistrationForm {
  role: 'donor' | 'charity';
  name: string;
  email: string;
  password: string;
  confirm: string;
  phone: string;
  city: string;
  address: string;
  donor_type: string;
  registration_number: string;
}

const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
const PHONE = /^\+?[0-9][0-9 ()-]{6,19}$/;
const REGISTRATION = /^[A-Za-z0-9][A-Za-z0-9\-/]{3,29}$/;

export function passwordError(password: string): string | undefined {
  if (!password) return 'Enter a password.';
  if (password.length < 8) return 'Use at least 8 characters.';
  if (password.length > 128) return 'Use at most 128 characters.';
  if (!/\p{L}/u.test(password) || !/\d/.test(password))
    return 'Include at least one letter and one number.';
  return undefined;
}

export function phoneError(phone: string): string | undefined {
  if (!phone.trim()) return 'Enter a phone number.';
  return PHONE.test(phone.trim()) ? undefined : 'Enter a valid phone number.';
}

export function validateRegistration(form: RegistrationForm): Errors<RegistrationForm> {
  const errors: Errors<RegistrationForm> = {};
  if (form.name.trim().length < 2)
    errors.name = form.role === 'charity' ? 'Enter the organisation name.' : 'Enter your name.';
  if (!EMAIL.test(form.email.trim())) errors.email = 'Enter a valid email address.';
  const password = passwordError(form.password);
  if (password) errors.password = password;
  if (form.confirm !== form.password) errors.confirm = 'The passwords do not match.';
  const phone = phoneError(form.phone);
  if (phone) errors.phone = phone;
  if (form.city.trim().length < 2) errors.city = 'Enter your city.';
  if (form.role === 'charity' && !REGISTRATION.test(form.registration_number.trim()))
    errors.registration_number = 'Enter your registration number (letters, digits, - or /).';
  return errors;
}
