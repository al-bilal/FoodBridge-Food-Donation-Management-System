import { Navigate, Outlet, useLocation } from 'react-router';
import type { Role } from '../api/types';
import { Skeleton } from '../components/Feedback';
import { homeFor } from '../lib/routes';
import { useAuth } from './authContext';

/**
 * Client-side route guard. It only keeps navigation tidy: the API enforces the
 * same rule on every request.
 */
export function RequireRole({ roles }: { roles?: Role[] }) {
  const { user, loading } = useAuth();
  const location = useLocation();
  if (loading) return <Skeleton lines={6} />;
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  if (roles && !roles.includes(user.role)) return <Navigate to={homeFor[user.role]} replace />;
  return <Outlet />;
}
