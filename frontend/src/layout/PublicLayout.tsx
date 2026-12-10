import { List, X } from '@phosphor-icons/react';
import { useEffect, useState } from 'react';
import { Link, NavLink, Outlet, useLocation } from 'react-router';
import { useAuth } from '../auth/authContext';
import { ButtonLink } from '../components/Button';
import { Logo } from '../components/Logo';
import { homeFor } from '../lib/routes';

export function PublicLayout() {
  const [open, setOpen] = useState(false);
  const { user } = useAuth();
  const { pathname } = useLocation();
  const [shownPath, setShownPath] = useState(pathname);
  if (shownPath !== pathname) {
    // Navigating closes the menu.
    setShownPath(pathname);
    setOpen(false);
  }
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);

  return (
    <>
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <header className="site-header">
        <div className="container">
          <Logo />
          <button
            type="button"
            className="menu-button"
            aria-expanded={open}
            aria-controls="site-nav"
            aria-label={open ? 'Close menu' : 'Open menu'}
            onClick={() => setOpen(!open)}
          >
            {open ? <X size={20} /> : <List size={20} />}
          </button>
          <nav id="site-nav" className={`site-nav${open ? ' open' : ''}`} aria-label="Main">
            <NavLink to="/how-it-works">How it works</NavLink>
            <NavLink to="/about">About</NavLink>
            {user ? (
              <ButtonLink to={homeFor[user.role]}>Go to my dashboard</ButtonLink>
            ) : (
              <>
                <NavLink to="/login">Sign in</NavLink>
                <ButtonLink to="/register">Join FoodBridge</ButtonLink>
              </>
            )}
          </nav>
        </div>
      </header>
      <main id="main" className="container">
        <Outlet />
      </main>
      <footer className="site-footer">
        <div className="container">
          <p>
            FoodBridge · A food donation management system. Object-oriented programming project.
          </p>
          <nav aria-label="Footer">
            <Link to="/how-it-works">How it works</Link>
            <Link to="/about">About</Link>
            <Link to="/register">Register</Link>
          </nav>
        </div>
      </footer>
    </>
  );
}
