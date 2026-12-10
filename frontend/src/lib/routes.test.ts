import { describe, expect, it } from 'vitest';
import { niceTicks } from '../charts/scale';
import { safeReturnPath } from './routes';

describe('return path after signing in', () => {
  it('goes back to a page inside the user’s own area', () => {
    expect(safeReturnPath('/donor/history', 'donor')).toBe('/donor/history');
  });

  it.each(['/admin', '//evil.example', 'https://evil.example', '/donorx', undefined])(
    'sends a donor home instead of %j',
    (path) => {
      expect(safeReturnPath(path, 'donor')).toBe('/donor');
    },
  );
});

describe('chart ticks', () => {
  it('covers the maximum with whole round steps', () => {
    expect(niceTicks(13)).toEqual([0, 5, 10, 15]);
    expect(niceTicks(0)).toEqual([0, 1]);
  });
});
