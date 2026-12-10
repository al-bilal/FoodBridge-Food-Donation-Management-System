// Create a new donation, or edit one that nobody has requested yet.
import { useState, type FormEvent } from 'react';
import { useNavigate, useParams } from 'react-router';
import { ApiError } from '../../api/client';
import {
  useAppConfig,
  useCreateDonation,
  useDonorDonation,
  useUpdateDonation,
} from '../../api/queries';
import type { AppConfig, DonationDetail } from '../../api/types';
import { useAuth } from '../../auth/authContext';
import { Button, ButtonLink } from '../../components/Button';
import { Alert, QueryView } from '../../components/Feedback';
import { SelectField, TextArea, TextField } from '../../components/Form';
import { PageHeader, Panel } from '../../components/Page';
import { useToast } from '../../components/toastContext';
import { addDays, todayIso } from '../../lib/format';
import { hasErrors, validateDonation, type DonationForm, type Errors } from '../../lib/validation';

function toForm(donation: DonationDetail): DonationForm {
  return {
    food_name: donation.food_name,
    category: donation.category,
    unit: donation.unit,
    quantity: String(donation.quantity),
    donation_date: donation.donation_date,
    expiry_date: donation.expiry_date,
    description: donation.description,
    pickup_address: donation.pickup_address ?? '',
  };
}

function Editor({ config, existing }: { config: AppConfig; existing?: DonationDetail }) {
  const { user } = useAuth();
  const navigate = useNavigate();
  const notify = useToast();
  const create = useCreateDonation();
  const update = useUpdateDonation(existing?.id ?? '');
  const today = todayIso();
  const original = existing ? toForm(existing) : undefined;
  const [form, setForm] = useState<DonationForm>(
    () =>
      original ?? {
        food_name: '',
        category: '',
        unit: 'meals',
        quantity: '',
        donation_date: today,
        expiry_date: addDays(today, 1),
        description: '',
        pickup_address: [user?.address, user?.city].filter(Boolean).join(', '),
      },
  );
  const [errors, setErrors] = useState<Errors<DonationForm>>({});
  const [failure, setFailure] = useState('');
  const limits = config.limits;
  const busy = create.isPending || update.isPending;

  const bind = (name: keyof DonationForm) => ({
    value: form[name],
    error: errors[name],
    onChange: (event: { target: { value: string } }) =>
      setForm((current) => ({ ...current, [name]: event.target.value })),
  });

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    const found = validateDonation(form, today, limits, original);
    setErrors(found);
    setFailure('');
    if (hasErrors(found)) return;
    const payload = { ...form, quantity: Number(form.quantity) };
    try {
      const saved = existing
        ? await update.mutateAsync(
            // Send only what changed, so untouched past dates are not re-validated.
            Object.fromEntries(
              Object.entries(payload).filter(
                ([key]) =>
                  form[key as keyof DonationForm] !== original?.[key as keyof DonationForm],
              ),
            ),
          )
        : await create.mutateAsync(payload);
      notify(existing ? 'Changes saved.' : `${saved.food_name} is now listed.`);
      await navigate(`/donor/donations/${saved.id}`);
    } catch (problem) {
      if (problem instanceof ApiError && problem.field && problem.field in form) {
        setErrors({ [problem.field]: problem.message });
      }
      setFailure((problem as Error).message);
    }
  };

  return (
    <Panel>
      <form className="form" onSubmit={(event) => void submit(event)} noValidate>
        {failure && <Alert>{failure}</Alert>}
        <div className="form-grid">
          <TextField
            label="Food name"
            placeholder="e.g. Chicken biryani"
            maxLength={limits.food_name_max}
            {...bind('food_name')}
          />
          <SelectField
            label="Category"
            placeholder="Choose a category"
            choices={config.categories}
            {...bind('category')}
          />
          <TextField
            label="Quantity"
            type="number"
            inputMode="numeric"
            min={1}
            max={limits.quantity_max}
            {...bind('quantity')}
          />
          <SelectField label="Unit" choices={config.units} {...bind('unit')} />
          <TextField
            label="Donation date"
            type="date"
            hint="The day the food is ready."
            {...bind('donation_date')}
          />
          <TextField
            label="Expiry date"
            type="date"
            hint="Last day it is safe to eat."
            {...bind('expiry_date')}
          />
        </div>
        <TextArea
          label="Description"
          optional
          hint="Packaging, storage, allergens: anything a charity should know."
          maxLength={limits.description_max}
          {...bind('description')}
        />
        <TextField
          label="Pickup address"
          optional
          hint="Shown to a charity only after its request is approved."
          maxLength={limits.pickup_address_max}
          {...bind('pickup_address')}
        />
        <div className="form-actions">
          <Button type="submit" busy={busy}>
            {existing ? 'Save changes' : 'List donation'}
          </Button>
          <ButtonLink
            variant="secondary"
            to={existing ? `/donor/donations/${existing.id}` : '/donor/donations'}
          >
            Cancel
          </ButtonLink>
        </div>
      </form>
    </Panel>
  );
}

export function NewDonationPage() {
  const config = useAppConfig();
  return (
    <>
      <PageHeader title="New donation" description="Tell charities what you can share." />
      <QueryView query={config}>{(data) => <Editor config={data} />}</QueryView>
    </>
  );
}

export function EditDonationPage() {
  const { id = '' } = useParams();
  const config = useAppConfig();
  const donation = useDonorDonation(id);
  return (
    <>
      <PageHeader
        title="Edit donation"
        back={{ to: `/donor/donations/${id}`, label: 'Back to donation' }}
      />
      <QueryView query={donation}>
        {(existing) =>
          existing.actions.can_edit ? (
            <QueryView query={config}>
              {(data) => <Editor config={data} existing={existing} />}
            </QueryView>
          ) : (
            <Alert kind="warning">
              This donation can no longer be edited, because a charity has requested it or it has
              expired.
            </Alert>
          )
        }
      </QueryView>
    </>
  );
}
