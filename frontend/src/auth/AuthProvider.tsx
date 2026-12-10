import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useCallback, useMemo, type ReactNode } from 'react';
import { api } from '../api/client';
import type { User } from '../api/types';
import { AuthContext, type AuthState } from './authContext';

type Session = { user: User | null };

export function AuthProvider({ children }: { children: ReactNode }) {
  const client = useQueryClient();
  const session = useQuery({
    queryKey: ['session'],
    queryFn: () => api.get<Session>('/api/auth/session'),
    staleTime: 60_000,
  });

  // Signing in or out drops every cached list, so one account never sees another's data.
  const startSession = useCallback(
    (user: User | null) => {
      client.removeQueries({
        predicate: (query) => !['session', 'config'].includes(String(query.queryKey[0])),
      });
      client.setQueryData<Session>(['session'], { user });
    },
    [client],
  );

  const value = useMemo<AuthState>(
    () => ({
      user: session.data?.user ?? null,
      loading: session.isPending,
      login: async (email, password) => {
        const result = await api.post<Session>('/api/auth/login', { email, password });
        startSession(result.user);
        return result.user as User;
      },
      register: async (details) => {
        const result = await api.post<Session>('/api/auth/register', details);
        startSession(result.user);
        return result.user as User;
      },
      logout: async () => {
        await api.post('/api/auth/logout');
        startSession(null);
      },
      setUser: (user) => client.setQueryData<Session>(['session'], { user }),
    }),
    [session.data, session.isPending, startSession, client],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
