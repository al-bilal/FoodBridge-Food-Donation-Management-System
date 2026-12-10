import { afterEach, describe, expect, it, vi } from 'vitest';
import { api, ApiError, buildUrl } from './client';

const reply = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });

afterEach(() => vi.unstubAllGlobals());

describe('API client', () => {
  it('leaves empty filters out of the address', () => {
    expect(buildUrl('/api/x', { q: 'rice', status: '', page: undefined })).toBe('/api/x?q=rice');
  });

  it('sends the same-origin header that the server requires for changes', async () => {
    const fetch = vi.fn().mockResolvedValue(reply(200, { ok: true }));
    vi.stubGlobal('fetch', fetch);
    await api.post('/api/x', { a: 1 });
    const init = fetch.mock.calls[0]?.[1] as RequestInit;
    expect(new Headers(init.headers).get('X-FoodBridge-Client')).toBe('web');
    expect(init.credentials).toBe('same-origin');
  });

  it('turns an error reply into an ApiError with its field', async () => {
    vi.stubGlobal(
      'fetch',
      vi
        .fn()
        .mockResolvedValue(
          reply(422, { error: { code: 'invalid', message: 'Too many.', field: 'quantity' } }),
        ),
    );
    const error = await api.get('/api/x').catch((problem: unknown) => problem);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 422, message: 'Too many.', field: 'quantity' });
  });

  it('explains a network failure', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('offline')));
    await expect(api.get('/api/x')).rejects.toMatchObject({ status: 0, code: 'network_error' });
  });
});
