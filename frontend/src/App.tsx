import { lazy, Suspense } from 'react';
import { Route, Routes } from 'react-router';
import { RequireRole } from './auth/RequireRole';
import { Skeleton } from './components/Feedback';
import { AppShell } from './layout/AppShell';
import { PublicLayout } from './layout/PublicLayout';
import CharityDashboard from './pages/charity/CharityDashboard';
import BrowsePage from './pages/charity/BrowsePage';
import CharityDonationDetail from './pages/charity/CharityDonationDetail';
import CharityRequests from './pages/charity/CharityRequests';
import { EditDonationPage, NewDonationPage } from './pages/donor/DonationFormPage';
import DonorDashboard from './pages/donor/DonorDashboard';
import DonorDonationDetail from './pages/donor/DonorDonationDetail';
import DonorDonations from './pages/donor/DonorDonations';
import DonorRequests from './pages/donor/DonorRequests';
import AboutPage from './pages/public/AboutPage';
import HowItWorksPage from './pages/public/HowItWorksPage';
import LandingPage from './pages/public/LandingPage';
import LoginPage from './pages/public/LoginPage';
import NotFoundPage from './pages/public/NotFoundPage';
import RegisterPage from './pages/public/RegisterPage';
import AccountPage from './pages/shared/AccountPage';
import RequestDetailPage from './pages/shared/RequestDetailPage';

// Only administrators need these, so they are downloaded on demand.
const AdminDashboard = lazy(() => import('./pages/admin/AdminDashboard'));
const AdminDonationDetail = lazy(() => import('./pages/admin/AdminDonationDetail'));
const AdminDonations = lazy(() => import('./pages/admin/AdminDonations'));
const AdminRequests = lazy(() => import('./pages/admin/AdminRequests'));
const AdminUserDetail = lazy(() => import('./pages/admin/AdminUserDetail'));
const AdminUsers = lazy(() => import('./pages/admin/AdminUsers'));
const ReportsPage = lazy(() => import('./pages/admin/ReportsPage'));

export function App() {
  return (
    <Suspense fallback={<Skeleton lines={6} />}>
      <Routes>
        <Route element={<PublicLayout />}>
          <Route index element={<LandingPage />} />
          <Route path="about" element={<AboutPage />} />
          <Route path="how-it-works" element={<HowItWorksPage />} />
          <Route path="login" element={<LoginPage />} />
          <Route path="register" element={<RegisterPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Route>

        <Route element={<RequireRole />}>
          <Route element={<AppShell />}>
            <Route path="account" element={<AccountPage />} />

            <Route path="donor" element={<RequireRole roles={['donor']} />}>
              <Route index element={<DonorDashboard />} />
              <Route path="donations" element={<DonorDonations scope="active" />} />
              <Route path="donations/new" element={<NewDonationPage />} />
              <Route path="donations/:id" element={<DonorDonationDetail />} />
              <Route path="donations/:id/edit" element={<EditDonationPage />} />
              <Route path="history" element={<DonorDonations scope="history" />} />
              <Route path="requests" element={<DonorRequests />} />
              <Route path="requests/:id" element={<RequestDetailPage audience="donor" />} />
            </Route>

            <Route path="charity" element={<RequireRole roles={['charity']} />}>
              <Route index element={<CharityDashboard />} />
              <Route path="browse" element={<BrowsePage />} />
              <Route path="donations/:id" element={<CharityDonationDetail />} />
              <Route path="requests" element={<CharityRequests key="active" scope="active" />} />
              <Route path="requests/:id" element={<RequestDetailPage audience="charity" />} />
              <Route path="history" element={<CharityRequests key="history" scope="history" />} />
            </Route>

            <Route path="admin" element={<RequireRole roles={['administrator']} />}>
              <Route index element={<AdminDashboard />} />
              <Route path="requests" element={<AdminRequests />} />
              <Route path="requests/:id" element={<RequestDetailPage audience="admin" />} />
              <Route path="donations" element={<AdminDonations />} />
              <Route path="donations/:id" element={<AdminDonationDetail />} />
              <Route path="users" element={<AdminUsers />} />
              <Route path="users/:id" element={<AdminUserDetail />} />
              <Route path="reports" element={<ReportsPage />} />
            </Route>
          </Route>
        </Route>
      </Routes>
    </Suspense>
  );
}
