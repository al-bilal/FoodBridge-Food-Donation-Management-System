import { useState, type FormEvent } from 'react';
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router';
import { ApiError } from '../../api/client';
import { useAppConfig } from '../../api/queries';
import { useAuth } from '../../auth/authContext';
import { Button } from '../../components/Button';
import { Alert } from '../../components/Feedback';
import { SelectField, TextField } from '../../components/Form';
import { PageHeader, Panel } from '../../components/Page';
import { useToast } from '../../components/toastContext';
import { homeFor } from '../../lib/routes';
import {
  hasErrors,
  validateRegistration,
  type Errors,
  type RegistrationForm,
} from '../../lib/validation';

export default function RegisterPage() {
  const { user, register } = useAuth();
  const config = useAppConfig();
  const navigate = useNavigate();
  const notify = useToast();
  const [params] = useSearchParams();
  const [form, setForm] = useState<RegistrationForm>({
    role: params.get('role') === 'charity' ? 'charity' : 'donor',
    name: '',
    email: '',
    password: '',
    confirm: '',
    phone: '',
    city: '',
    address: '',
    donor_type: 'individual',
    registration_number: '',
  });
  const [errors, setErrors] = useState<Errors<RegistrationForm>>({});
  const [failure, setFailure] = useState('');
  const [busy, setBusy] = useState(false);

  if (user && !busy) return <Navigate to={homeFor[user.role]} replace />;

  const charity = form.role === 'charity';
  const bind = (name: keyof RegistrationForm) => ({
    value: form[name],
    error: errors[name],
    onChange: (event: { target: { value: string } }) =>
      setForm((current) => ({ ...current, [name]: event.target.value })),
  });

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    const found = validateRegistration(form);
    setErrors(found);
    setFailure('');
    if (hasErrors(found)) return;
    const { role, name, email, password, phone, city, address } = form;
    const common = { role, name, email, password, phone, city, address };
    setBusy(true);
    try {
      const created = await register({
        ...common,
        ...(charity
          ? { registration_number: form.registration_number }
          : { donor_type: form.donor_type }),
      });
      notify(`Welcome to FoodBridge, ${created.name}.`);
      await navigate(homeFor[created.role], { replace: true });
    } catch (problem) {
      if (problem instanceof ApiError && problem.field && problem.field in form) {
        setErrors({ [problem.field]: problem.message });
      }
      setFailure((problem as Error).message);
      setBusy(false);
    }
  };

  return (
    <div className="auth single">
      <div className="stack">
        <PageHeader title="Create your account" description="Free for donors and charities." />
        <Panel>
          <form className="form" onSubmit={(event) => void submit(event)} noValidate>
            {failure && <Alert>{failure}</Alert>}
            <fieldset className="role-switch">
              <legend className="sr-only">Account type</legend>
              {(
                [
                  ['donor', 'I have food to give', 'Donor account'],
                  ['charity', 'We serve people', 'Charity account'],
                ] as const
              ).map(([value, title, note]) => (
                <label key={value} className="role-option">
                  <input
                    type="radio"
                    name="role"
                    value={value}
                    checked={form.role === value}
                    onChange={() => {
                      setForm((current) => ({ ...current, role: value }));
                      setErrors({});
                    }}
                  />
                  <span>
                    <strong>{title}</strong>
                    <span className="table-sub">{note}</span>
                  </span>
                </label>
              ))}
            </fieldset>
            <div className="form-grid">
              <TextField
                label={charity ? 'Organisation name' : 'Name or business name'}
                autoComplete="organization"
                maxLength={80}
                {...bind('name')}
              />
              {charity ? (
                <TextField
                  label="Registration number"
                  hint="For example PK-LHR-2019-114"
                  maxLength={30}
                  {...bind('registration_number')}
                />
              ) : (
                <SelectField
                  label="Donor type"
                  choices={config.data?.donor_types ?? []}
                  {...bind('donor_type')}
                />
              )}
              <TextField
                label="Email address"
                type="email"
                autoComplete="email"
                {...bind('email')}
              />
              <TextField label="Phone" type="tel" autoComplete="tel" {...bind('phone')} />
              <TextField label="City" autoComplete="address-level2" {...bind('city')} />
              <TextField
                label="Address"
                optional
                autoComplete="street-address"
                maxLength={160}
                {...bind('address')}
              />
              <TextField
                label="Password"
                type="password"
                autoComplete="new-password"
                hint="At least 8 characters, with a letter and a number."
                {...bind('password')}
              />
              <TextField
                label="Confirm password"
                type="password"
                autoComplete="new-password"
                {...bind('confirm')}
              />
            </div>
            <Button type="submit" size="lg" busy={busy}>
              Create account
            </Button>
            <p className="small muted">
              Already registered? <Link to="/login">Sign in</Link>
            </p>
          </form>
        </Panel>
      </div>
    </div>
  );
}
