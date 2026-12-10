import { useState, type FormEvent } from 'react';
import { Link, Navigate, useLocation, useNavigate } from 'react-router';
import { useAppConfig } from '../../api/queries';
import { useAuth } from '../../auth/authContext';
import { Button } from '../../components/Button';
import { Alert } from '../../components/Feedback';
import { TextField } from '../../components/Form';
import { PageHeader, Panel } from '../../components/Page';
import { safeReturnPath } from '../../lib/routes';

export default function LoginPage() {
  const { user, login } = useAuth();
  const config = useAppConfig();
  const navigate = useNavigate();
  const from = (useLocation().state as { from?: string } | null)?.from;
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  if (user && !busy) return <Navigate to={safeReturnPath(from, user.role)} replace />;

  const signIn = async (address: string, secret: string) => {
    setError('');
    if (!address.trim() || !secret) {
      setError('Enter your email address and password.');
      return;
    }
    setBusy(true);
    try {
      const signedIn = await login(address.trim(), secret);
      await navigate(safeReturnPath(from, signedIn.role), { replace: true });
    } catch (problem) {
      setError((problem as Error).message);
      setBusy(false);
    }
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    void signIn(email, password);
  };

  const demo = config.data?.demo_accounts ?? [];
  return (
    <div className={`auth${demo.length ? '' : ' single'}`}>
      <div className="stack">
        <PageHeader title="Sign in" />
        <Panel>
          <form className="form" onSubmit={submit} noValidate>
            {error && <Alert>{error}</Alert>}
            <TextField
              label="Email address"
              type="email"
              autoComplete="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
            <TextField
              label="Password"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
            <Button type="submit" size="lg" busy={busy}>
              Sign in
            </Button>
            <p className="small muted">
              New here? <Link to="/register">Create an account</Link>
            </p>
          </form>
        </Panel>
      </div>

      {demo.length > 0 && (
        <aside className="stack demo-accounts">
          <Panel title="Try the demo" flush>
            <ul className="list">
              {demo.map((account) => (
                <li key={account.email}>
                  <button
                    type="button"
                    className="row"
                    disabled={busy}
                    onClick={() => void signIn(account.email, account.password)}
                  >
                    <span>
                      <span className="row-title">Sign in as {account.role_label}</span>
                      <span className="row-meta">{account.name}</span>
                      <span className="row-meta">
                        {account.email} · {account.password}
                      </span>
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </Panel>
        </aside>
      )}
    </div>
  );
}
