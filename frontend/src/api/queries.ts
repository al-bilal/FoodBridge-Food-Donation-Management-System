// TanStack Query hooks: one place that knows every endpoint and its cache key.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from './client';
import type {
  Analytics,
  AppConfig,
  CharityDonationView,
  Donation,
  DonationActionResult,
  DonationDetail,
  FoodRequest,
  PublicDonation,
  PublicImpact,
  RequestActionResult,
  RequestDetail,
  User,
  UserActivity,
  AdminDashboard,
  CharityDashboard,
  DonorDashboard,
} from './types';

export interface DonationFilters {
  scope?: string;
  status?: string;
  q?: string;
  category?: string;
  sort?: string;
}

export interface RequestFilters {
  scope?: string;
  status?: string;
  q?: string;
}

export interface DonationInput {
  food_name: string;
  category: string;
  unit: string;
  quantity: number;
  donation_date: string;
  expiry_date: string;
  description: string;
  pickup_address: string;
}

export const useAppConfig = () =>
  useQuery({
    queryKey: ['config'],
    queryFn: () => api.get<AppConfig>('/api/config'),
    staleTime: Infinity,
  });

export const usePublicImpact = () =>
  useQuery({ queryKey: ['impact'], queryFn: () => api.get<PublicImpact>('/api/public/impact') });

export const usePublicDonations = () =>
  useQuery({
    queryKey: ['public-donations'],
    queryFn: () => api.get<PublicDonation[]>('/api/public/donations'),
  });

export const useDashboard = <T extends DonorDashboard | CharityDashboard | AdminDashboard>() =>
  useQuery({ queryKey: ['dashboard'], queryFn: () => api.get<T>('/api/dashboard') });

// ------------------------------------------------------------------- donor --

export const useDonorDonations = (filters: DonationFilters) =>
  useQuery({
    queryKey: ['donor', 'donations', filters],
    queryFn: () => api.get<Donation[]>('/api/donor/donations', { ...filters }),
    placeholderData: (previous) => previous,
  });

export const useDonorDonation = (id: string) =>
  useQuery({
    queryKey: ['donor', 'donation', id],
    queryFn: () => api.get<DonationDetail>(`/api/donor/donations/${encodeURIComponent(id)}`),
  });

export const useDonorRequests = (filters: RequestFilters) =>
  useQuery({
    queryKey: ['donor', 'requests', filters],
    queryFn: () => api.get<FoodRequest[]>('/api/donor/requests', { ...filters }),
    placeholderData: (previous) => previous,
  });

export const useDonorRequest = (id: string) =>
  useQuery({
    queryKey: ['donor', 'request', id],
    queryFn: () => api.get<RequestDetail>(`/api/donor/requests/${encodeURIComponent(id)}`),
  });

// ----------------------------------------------------------------- charity --

export const useBrowseDonations = (filters: DonationFilters) =>
  useQuery({
    queryKey: ['charity', 'donations', filters],
    queryFn: () => api.get<Donation[]>('/api/charity/donations', { ...filters }),
    placeholderData: (previous) => previous,
  });

export const useCharityDonation = (id: string) =>
  useQuery({
    queryKey: ['charity', 'donation', id],
    queryFn: () => api.get<CharityDonationView>(`/api/charity/donations/${encodeURIComponent(id)}`),
  });

export const useCharityRequests = (filters: RequestFilters) =>
  useQuery({
    queryKey: ['charity', 'requests', filters],
    queryFn: () => api.get<FoodRequest[]>('/api/charity/requests', { ...filters }),
    placeholderData: (previous) => previous,
  });

export const useCharityRequest = (id: string) =>
  useQuery({
    queryKey: ['charity', 'request', id],
    queryFn: () => api.get<RequestDetail>(`/api/charity/requests/${encodeURIComponent(id)}`),
  });

// ------------------------------------------------------------------- admin --

export const useAdminUsers = (filters: { role?: string; q?: string }) =>
  useQuery({
    queryKey: ['admin', 'users', filters],
    queryFn: () => api.get<User[]>('/api/admin/users', { ...filters }),
    placeholderData: (previous) => previous,
  });

export const useAdminUser = (id: string) =>
  useQuery({
    queryKey: ['admin', 'user', id],
    queryFn: () => api.get<UserActivity>(`/api/admin/users/${encodeURIComponent(id)}`),
  });

export const useAdminDonations = (filters: DonationFilters) =>
  useQuery({
    queryKey: ['admin', 'donations', filters],
    queryFn: () => api.get<Donation[]>('/api/admin/donations', { ...filters }),
    placeholderData: (previous) => previous,
  });

export const useAdminDonation = (id: string) =>
  useQuery({
    queryKey: ['admin', 'donation', id],
    queryFn: () => api.get<DonationDetail>(`/api/admin/donations/${encodeURIComponent(id)}`),
  });

export const useAdminRequests = (filters: RequestFilters) =>
  useQuery({
    queryKey: ['admin', 'requests', filters],
    queryFn: () => api.get<FoodRequest[]>('/api/admin/requests', { ...filters }),
    placeholderData: (previous) => previous,
  });

export const useAdminRequest = (id: string) =>
  useQuery({
    queryKey: ['admin', 'request', id],
    queryFn: () => api.get<RequestDetail>(`/api/admin/requests/${encodeURIComponent(id)}`),
  });

export const useAnalytics = () =>
  useQuery({
    queryKey: ['admin', 'analytics'],
    queryFn: () => api.get<Analytics>('/api/admin/reports/analytics'),
  });

// --------------------------------------------------------------- mutations --

/** A mutation that refreshes every cached list afterwards (data is interlinked). */
function useWrite<TInput, TResult>(
  mutationFn: (input: TInput) => Promise<TResult>,
  isGone: (key: readonly unknown[], input: TInput) => boolean = () => false,
) {
  const client = useQueryClient();
  return useMutation({
    mutationFn,
    onSettled: (_result, _error, input) =>
      client.invalidateQueries({
        predicate: ({ queryKey }) =>
          queryKey[0] !== 'config' && queryKey[0] !== 'session' && !isGone(queryKey, input),
      }),
  });
}

export const useCreateDonation = () =>
  useWrite((input: DonationInput) => api.post<DonationDetail>('/api/donor/donations', input));

export const useUpdateDonation = (id: string) =>
  useWrite((input: Partial<DonationInput>) =>
    api.patch<DonationDetail>(`/api/donor/donations/${encodeURIComponent(id)}`, input),
  );

export const useDeleteDonation = (scope: 'donor' | 'admin') =>
  useWrite(
    (id: string) =>
      api.delete<{ message: string }>(`/api/${scope}/donations/${encodeURIComponent(id)}`),
    // Refetching the record that was just deleted would only produce a 404.
    (key, id) => key[1] === 'donation' && key[2] === id,
  );

export const useExpireDonation = (scope: 'donor' | 'admin') =>
  useWrite(({ id, reason }: { id: string; reason: string }) =>
    api.post<DonationActionResult>(`/api/${scope}/donations/${encodeURIComponent(id)}/expire`, {
      reason,
    }),
  );

export const useSubmitRequest = () =>
  useWrite((input: { donation_id: string; quantity: number; note: string }) =>
    api.post<RequestDetail>('/api/charity/requests', input),
  );

export const useReviewRequest = () =>
  useWrite(
    ({
      id,
      action,
      reason,
    }: {
      id: string;
      action: 'approve' | 'reject' | 'complete';
      reason?: string;
    }) =>
      api.post<RequestActionResult>(
        `/api/admin/requests/${encodeURIComponent(id)}/${action}`,
        action === 'reject' ? { reason } : undefined,
      ),
  );

export const useResetDemo = () =>
  useWrite(() => api.post<{ message: string }>('/api/admin/demo/reset'));
