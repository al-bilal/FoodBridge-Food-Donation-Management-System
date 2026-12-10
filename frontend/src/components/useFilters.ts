import { useCallback } from 'react';
import { useSearchParams } from 'react-router';

/** Keeps list filters in the URL, so they survive reload, back and sharing. */
export function useFilters() {
  const [params, setParams] = useSearchParams();
  const get = useCallback((key: string, fallback = '') => params.get(key) ?? fallback, [params]);
  const set = useCallback(
    (key: string, value: string) =>
      setParams(
        (current) => {
          const next = new URLSearchParams(current);
          if (value) next.set(key, value);
          else next.delete(key);
          return next;
        },
        { replace: true },
      ),
    [setParams],
  );
  return { get, set, active: [...params.keys()].length > 0, clear: () => setParams({}) };
}
