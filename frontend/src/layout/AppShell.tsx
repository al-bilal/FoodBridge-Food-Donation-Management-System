import {
  ChartBar,
  ClockCounterClockwise,
  House,
  List,
  ListChecks,
  MagnifyingGlass,
  Package,
  PlusCircle,
  SignOut,
  Tray,
  UserCircle,
  UsersThree,
  type Icon,
} from '@phosphor-icons/react';
import { Suspense, useEffect, useState } from 'react';
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router';
import { useAppConfig } from '../api/queries';
import type { Role } from '../api/types';
import { useAuth } from '../auth/authContext';
import { Skeleton } from '../components/Feedback';
import { Logo } from '../components/Logo';
import { useToast } from '../components/toastContext';
import { homeFor } from '../lib/routes';

type NavItem = [to: string, label: string, icon: Icon, end?: boolean];

const navigation: Record<Role, NavItem[]> = {
  donor: [
    ['/donor', 'Dashboard', House, true],
    ['/donor/donations', 'My donations', Package, true],
    ['/donor/donations/new', 'New donation', PlusCircle],
    ['/donor/requests', 'Incoming requests', Tray],
    ['/donor/history', 'History', ClockCounterClockwise],
  ],
  charity: [
    ['/charity', 'Dashboard', House, true],
    ['/charity/browse', 'Browse food', MagnifyingGlass],
    ['/charity/requests', 'My requests', ListChecks],
    ['/charity/history', 'History', ClockCounterClockwise],
  ],
  administrator: [
    ['/admin', 'Dashboard', House, true],
    ['/admin/requests', 'Requests', ListChecks],
    ['/admin/donations', 'Donations', Package],
    ['/admin/users', 'Users', UsersThree],
    ['/admin/reports', 'Reports', ChartBar],
  ],
};

export function AppShell() {
  const { user, logout } = useAuth();
  const config = useAppConfig();
  const notify = useToast();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);

  const [shownPath, setShownPath] = useState(pathname);
  if (shownPath !== pathname) {
    // Navigating closes the menu.
    setShownPath(pathname);
    setOpen(false);
  }
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => event.key === 'Escape' && setOpen(false);
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  if (!user) return null;

  const signOut = async () => {
    try {
      await navigate('/', { replace: true });
      await logout();
    } catch (error) {
      notify((error as Error).message, 'error');
    }
  };

  return (
    <div className="app">
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <div className="app-bar">
        <Logo to={homeFor[user.role]} />
        <button
          type="button"
          className="menu-button"
          aria-expanded={open}
          aria-controls="sidebar"
          aria-label="Open menu"
          onClick={() => setOpen(true)}
        >
          <List size={20} />
        </button>
      </div>
      <button
        type="button"
        className={`scrim${open ? ' open' : ''}`}
        aria-label="Close menu"
        tabIndex={open ? 0 : -1}
        onClick={() => setOpen(false)}
      />
      <aside id="sidebar" className={`sidebar${open ? ' open' : ''}`}>
        <Logo to={homeFor[user.role]} />
        <nav className="side-nav" aria-label={`${user.role_label} menu`}>
          {navigation[user.role].map(([to, label, Glyph, end]) => (
            <NavLink key={to} to={to} end={end}>
              <Glyph size={19} aria-hidden="true" />
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="side-user">
          <div>
            <strong>{user.name}</strong>
            <div>{user.role_label}</div>
          </div>
          <NavLink to="/account">
            <UserCircle size={17} aria-hidden="true" />
            Account
          </NavLink>
          <button type="button" onClick={() => void signOut()}>
            <SignOut size={17} aria-hidden="true" />
            Sign out
          </button>
        </div>
      </aside>
      <main id="main" className="main">
        <div className="main-inner">
          {config.data?.demo_mode && (
            <p className="demo-note">
              Demonstration mode · all people and food shown are fictional.
            </p>
          )}
          <Suspense fallback={<Skeleton lines={6} />}>
            <Outlet />
          </Suspense>
        </div>
      </main>
    </div>
  );
}
