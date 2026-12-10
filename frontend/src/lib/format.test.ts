import { describe, expect, it } from 'vitest';
import { addDays, expiryLabel, formatDate, formatHours, isUrgent, toIsoDate } from './format';

describe('dates', () => {
  it('keeps a calendar date on the same day in any timezone', () => {
    expect(formatDate('2026-03-01')).toBe('1 Mar 2026');
    expect(toIsoDate(new Date(2026, 0, 5))).toBe('2026-01-05');
  });

  it('adds days across month and year ends', () => {
    expect(addDays('2026-12-31', 1)).toBe('2027-01-01');
    expect(addDays('2028-02-28', 1)).toBe('2028-02-29');
  });
});

describe('expiry wording', () => {
  it('names today and tomorrow', () => {
    expect(expiryLabel(0)).toBe('Expires today');
    expect(expiryLabel(1)).toBe('Expires tomorrow');
  });

  it('marks only food that is about to expire as urgent', () => {
    expect(isUrgent(0)).toBe(true);
    expect(isUrgent(30)).toBe(false);
    expect(isUrgent(-1)).toBe(false);
  });

  it('shows a dash when there is no average yet', () => {
    expect(formatHours(null)).toBe('—');
  });
});
