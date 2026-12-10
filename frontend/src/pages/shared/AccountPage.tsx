import { useState, type FormEvent } from 'react';
import { api, ApiError } from '../../api/client';
import type { User } from '../../api/types';
import { useAuth } from '../../auth/authContext';
import { Button } from '../../components/Button';
import { Alert } from '../../components/Feedback';
import { TextField } from '../../components/Form';
import { Facts, PageHeader, Panel } from '../../components/Page';
import { useToast } from '../../components/toastContext';
import { formatDate, toIsoDate } from '../../lib/format';
import { passwordError, phoneError } from '../../lib/validation';

function ProfileForm({ user }: { user: User }) {
  const { setUser } = useAuth();
  const notify = useToast();
  const [form, setForm] = useState({
    name: user.name,
    phone: user.phone,
    city: user.city,
    address: user.address,
  });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [failure, setFailure] = useState('');
  const [busy, setBusy] = useState(false);
  const contactRequired = user.role !== 'administrator';

  const bind = (name: keyof typeof form) => ({
    value: form[name],
    error: errors[name],
    disabled: user.is_demo_account,
    onChange: (event: { target: { value: string } }) =>
      setForm((current) => ({ ...current, [name]: event.target.value })),
  });

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    const found: Record<string, string> = {};
    if (form.name.trim().length < 2) found.name = 'Enter a name.';
    if (contactRequired || form.phone) {
      const phone = phoneError(form.phone);
      if (phone) found.phone = phone;
    }
    if (contactRequired && form.city.trim().length < 2) found.city = 'Enter your city.';
    setErrors(found);
    setFailure('');
    if (Object.keys(found).length) return;
    setBusy(true);
    try {
      setUser(await api.patch<User>('/api/account/profile', form));
      notify('Profile saved.');
    } catch (problem) {
      setFailure((problem as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className="form" onSubmit={(event) => void submit(event)} noValidate>
      {failure && <Alert>{failure}</Alert>}
      <div className="form-grid">
        <TextField label="Name" maxLength={80} {...bind('name')} />
        <TextField label="Phone" type="tel" {...bind('phone')} />
        <TextField label="City" {...bind('city')} />
        <TextField label="Address" optional maxLength={160} {...bind('address')} />
      </div>
      <div className="form-actions">
        <Button type="submit" busy={busy} disabled={user.is_demo_account}>
          Save profile
        </Button>
      </div>
    </form>
  );
}

function PasswordForm({ user }: { user: User }) {
  const { setUser } = useAuth();
  const notify = useToast();
  const empty = { current_password: '', new_password: '', confirm: '' };
  const [form, setForm] = useState(empty);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [failure, setFailure] = useState('');
  const [busy, setBusy] = useState(false);

  const bind = (name: keyof typeof form) => ({
    type: 'password',
    value: form[name],
    error: errors[name],
    disabled: user.is_demo_account,
    onChange: (event: { target: { value: string } }) =>
      setForm((current) => ({ ...current, [name]: event.target.value })),
  });

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    const found: Record<string, string> = {};
    if (!form.current_password) found.current_password = 'Enter your current password.';
    const weak = passwordError(form.new_password);
    if (weak) found.new_password = weak;
    if (form.confirm !== form.new_password) found.confirm = 'The passwords do not match.';
    setErrors(found);
    setFailure('');
    if (Object.keys(found).length) return;
    setBusy(true);
    try {
      const result = await api.post<{ user: User }>('/api/account/password', {
        current_password: form.current_password,
        new_password: form.new_password,
      });
      setUser(result.user);
      setForm(empty);
      notify('Password changed. Other devices have been signed out.');
    } catch (problem) {
      if (problem instanceof ApiError && problem.field) {
        setErrors({ [problem.field]: problem.message });
      } else setFailure((problem as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className="form" onSubmit={(event) => void submit(event)} noValidate>
      {failure && <Alert>{failure}</Alert>}
      <TextField
        label="Current password"
        autoComplete="current-password"
        {...bind('current_password')}
      />
      <div className="form-grid">
        <TextField label="New password" autoComplete="new-password" {...bind('new_password')} />
        <TextField label="Confirm new password" autoComplete="new-password" {...bind('confirm')} />
      </div>
      <div className="form-actions">
        <Button type="submit" busy={busy} disabled={user.is_demo_account}>
          Change password
        </Button>
      </div>
    </form>
  );
}

export default function AccountPage() {
  const { user } = useAuth();
  if (!user) return null;
  const facts: [string, string][] = [
    ['Email', user.email],
    ['Account type', user.role_label],
    ['Member since', formatDate(toIsoDate(new Date(user.created_at)))],
  ];
  if (user.donor_type_label) facts.push(['Donor type', user.donor_type_label]);
  if (user.registration_number) facts.push(['Registration number', user.registration_number]);

  return (
    <>
      <PageHeader title="Account" description="Your profile and password." />
      <div className="stack">
        {user.is_demo_account && (
          <Alert kind="info">
            This is a shared demo account, so its details cannot be changed. Register your own
            account to try these settings.
          </Alert>
        )}
        <Panel>
          <Facts items={facts} />
        </Panel>
        <Panel title="Profile">
          <ProfileForm user={user} />
        </Panel>
        <Panel title="Password">
          <PasswordForm user={user} />
        </Panel>
      </div>
    </>
  );
}
