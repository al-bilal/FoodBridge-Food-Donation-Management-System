const dateFormat = new Intl.DateTimeFormat('en-GB', {
  day: 'numeric',
  month: 'short',
  year: 'numeric',
});
const dateTimeFormat = new Intl.DateTimeFormat('en-GB', {
  day: 'numeric',
  month: 'short',
  hour: '2-digit',
  minute: '2-digit',
});
const shortDateFormat = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short' });
const numberFormat = new Intl.NumberFormat('en-US');

/** Parse "YYYY-MM-DD" as a local calendar date (never shifted by time zones). */
export function parseDate(value: string): Date {
  const [year = 1970, month = 1, day = 1] = value.split('-').map(Number);
  return new Date(year, month - 1, day);
}

export const formatDate = (value: string) => dateFormat.format(parseDate(value));
export const formatShortDate = (value: string) => shortDateFormat.format(parseDate(value));
export const formatDateTime = (value: string) => dateTimeFormat.format(new Date(value));
export const formatNumber = (value: number) => numberFormat.format(value);

export function toIsoDate(date: Date): string {
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  return `${date.getFullYear()}-${month}-${day}`;
}

export function addDays(isoDate: string, days: number): string {
  const date = parseDate(isoDate);
  date.setDate(date.getDate() + days);
  return toIsoDate(date);
}

export const todayIso = () => toIsoDate(new Date());

export function timeAgo(value: string, now: Date = new Date()): string {
  const seconds = Math.max(0, Math.round((now.getTime() - new Date(value).getTime()) / 1000));
  if (seconds < 60) return 'just now';
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours} h ago`;
  const days = Math.round(hours / 24);
  if (days < 30) return days === 1 ? 'yesterday' : `${days} days ago`;
  return formatDate(toIsoDate(new Date(value)));
}

/** Human wording for how close a donation is to expiring. */
export function expiryLabel(daysLeft: number): string {
  if (daysLeft < 0) return daysLeft === -1 ? 'Expired yesterday' : `Expired ${-daysLeft} days ago`;
  if (daysLeft === 0) return 'Expires today';
  if (daysLeft === 1) return 'Expires tomorrow';
  return `Expires in ${daysLeft} days`;
}

export const isUrgent = (daysLeft: number) => daysLeft >= 0 && daysLeft <= 1;

export function formatAmount(amount: number, unit: string): string {
  if (unit === 'kg') return `${formatNumber(amount)} kg`;
  const word = amount === 1 ? unit.replace(/s$/, '') : unit;
  return `${formatNumber(amount)} ${word}`;
}

export function formatHours(hours: number | null): string {
  if (hours === null) return '—';
  if (hours < 1) return `${Math.round(hours * 60)} min`;
  if (hours < 48) return `${hours.toFixed(1)} h`;
  return `${(hours / 24).toFixed(1)} days`;
}
