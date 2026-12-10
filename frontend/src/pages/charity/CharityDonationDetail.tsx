import { useState, type FormEvent } from 'react';
import { useNavigate, useParams } from 'react-router';
import { useAppConfig, useCharityDonation, useSubmitRequest } from '../../api/queries';
import type { CharityDonationView } from '../../api/types';
import { Button } from '../../components/Button';
import { Alert, QueryView } from '../../components/Feedback';
import { TextArea, TextField } from '../../components/Form';
import { PageHeader, Panel } from '../../components/Page';
import { RequestList } from '../../components/Requests';
import { useToast } from '../../components/toastContext';
import { formatAmount } from '../../lib/format';
import { quantityError } from '../../lib/validation';
import { ContactCard, DonationSummary } from '../shared/DonationSummary';

function RequestForm({ view }: { view: CharityDonationView }) {
  const { donation } = view;
  const config = useAppConfig();
  const submitRequest = useSubmitRequest();
  const notify = useToast();
  const navigate = useNavigate();
  const [quantity, setQuantity] = useState('');
  const [note, setNote] = useState('');
  const [touched, setTouched] = useState(false);
  const problem = quantityError(quantity, donation.available_quantity) || undefined;

  const submit = (event: FormEvent) => {
    event.preventDefault();
    setTouched(true);
    if (problem) return;
    submitRequest.mutate(
      { donation_id: donation.id, quantity: Number(quantity), note: note.trim() },
      {
        onSuccess: (created) => {
          notify('Request sent. An administrator will review it.');
          void navigate(`/charity/requests/${created.id}`);
        },
      },
    );
  };

  return (
    <Panel title="Request this food">
      <form className="form" onSubmit={submit} noValidate>
        {submitRequest.error && <Alert>{submitRequest.error.message}</Alert>}
        <TextField
          label={`Quantity (${donation.unit_label.toLowerCase()})`}
          type="number"
          inputMode="numeric"
          min={1}
          max={donation.available_quantity}
          hint={`Up to ${formatAmount(donation.available_quantity, donation.unit)} available.`}
          error={touched ? problem : undefined}
          value={quantity}
          onChange={(event) => setQuantity(event.target.value)}
        />
        <TextArea
          label="Note"
          optional
          hint="Who it is for, or when you can collect."
          maxLength={config.data?.limits.request_note_max ?? 300}
          value={note}
          onChange={(event) => setNote(event.target.value)}
        />
        <Button type="submit" variant="accent" busy={submitRequest.isPending}>
          Send request
        </Button>
      </form>
    </Panel>
  );
}

export default function CharityDonationDetail() {
  const { id = '' } = useParams();
  const query = useCharityDonation(id);
  return (
    <QueryView query={query} lines={8}>
      {(view) => (
        <>
          <PageHeader
            title={view.donation.food_name}
            description={`Offered by ${view.donation.donor.name}, ${view.donation.donor.city}`}
            back={{ to: '/charity/browse', label: 'Browse food' }}
          />
          <div className="columns">
            <div className="stack">
              <DonationSummary donation={view.donation} />
              {view.my_requests.length > 0 && (
                <Panel title="Your requests for this food" flush>
                  <RequestList requests={view.my_requests} audience="charity" />
                </Panel>
              )}
            </div>
            <div className="stack">
              {view.can_request ? (
                <RequestForm view={view} />
              ) : (
                <Alert kind="info">
                  {view.my_requests.some((request) => request.status === 'pending')
                    ? 'You already have a request for this food under review.'
                    : 'This food can no longer be requested.'}
                </Alert>
              )}
              {view.donation.donor_contact && (
                <ContactCard
                  title="Collect from"
                  contact={view.donation.donor_contact}
                  pickup={view.donation.pickup_address}
                />
              )}
            </div>
          </div>
        </>
      )}
    </QueryView>
  );
}
