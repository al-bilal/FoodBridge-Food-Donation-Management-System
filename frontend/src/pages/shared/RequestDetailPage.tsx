// One request, seen by its charity, by the donor, or by an administrator.
import type { UseQueryResult } from '@tanstack/react-query';
import { Link, useParams } from 'react-router';
import { useAdminRequest, useCharityRequest, useDonorRequest } from '../../api/queries';
import type { RequestDetail } from '../../api/types';
import { Alert, QueryView } from '../../components/Feedback';
import { Facts, PageHeader, Panel } from '../../components/Page';
import { ReviewActions } from '../../components/ReviewActions';
import { RequestBadge } from '../../components/StatusBadge';
import { Timeline } from '../../components/Timeline';
import { formatDate, formatDateTime } from '../../lib/format';
import { ContactCard } from './DonationSummary';

type Audience = 'donor' | 'charity' | 'admin';

const donationPath: Record<Audience, string> = {
  donor: '/donor/donations',
  charity: '/charity/donations',
  admin: '/admin/donations',
};

function RequestView({ request, audience }: { request: RequestDetail; audience: Audience }) {
  return (
    <>
      <PageHeader
        title={`${request.quantity_label} · ${request.food_name}`}
        description={`Request ${request.id}`}
        back={{ to: `/${audience}/requests`, label: 'Back to requests' }}
        actions={<ReviewActions request={request} size="md" />}
      />
      <div className="columns">
        <div className="stack">
          <Panel
            title="Request"
            actions={<RequestBadge status={request.status} auto={request.closed_automatically} />}
          >
            <div className="stack">
              {request.status === 'rejected' && request.decision_note && (
                <Alert kind="error">{request.decision_note}</Alert>
              )}
              {request.status === 'approved' && audience === 'charity' && (
                <Alert kind="success">
                  Approved. Arrange collection with the donor using the details on this page.
                </Alert>
              )}
              {request.status === 'pending' && audience !== 'admin' && (
                <Alert kind="info">
                  Waiting for an administrator. No food is reserved until the request is approved.
                </Alert>
              )}
              <Facts
                items={[
                  ['Charity', request.charity.name],
                  ['Donor', request.donor.name],
                  ['Quantity', request.quantity_label],
                  ['Requested', formatDateTime(request.created_at)],
                  ['Decided', request.decided_at ? formatDateTime(request.decided_at) : '—'],
                  ['Collected', request.completed_at ? formatDateTime(request.completed_at) : '—'],
                ]}
              />
              {request.note && (
                <p>
                  <strong>Note from the charity:</strong> {request.note}
                </p>
              )}
              {request.donation ? (
                <p className="small">
                  <Link to={`${donationPath[audience]}/${request.donation_id}`}>View donation</Link>
                  <span className="muted">
                    {' '}
                    · {request.donation.status_label}, expires{' '}
                    {formatDate(request.donation.expiry_date)}
                  </span>
                </p>
              ) : (
                <p className="small muted">The donor has since removed this donation.</p>
              )}
            </div>
          </Panel>
        </div>
        <div className="stack">
          {request.donor_contact && audience !== 'donor' && (
            <ContactCard
              title="Collect from"
              contact={request.donor_contact}
              pickup={request.pickup_address}
            />
          )}
          {request.charity_contact && audience !== 'charity' && (
            <ContactCard title="Charity contact" contact={request.charity_contact} />
          )}
          <Panel title="History">
            <Timeline events={request.timeline} />
          </Panel>
        </div>
      </div>
    </>
  );
}

function Loaded({ query, audience }: { query: UseQueryResult<RequestDetail>; audience: Audience }) {
  return (
    <QueryView query={query}>
      {(request) => <RequestView request={request} audience={audience} />}
    </QueryView>
  );
}

function DonorRequest({ id }: { id: string }) {
  return <Loaded query={useDonorRequest(id)} audience="donor" />;
}
function CharityRequest({ id }: { id: string }) {
  return <Loaded query={useCharityRequest(id)} audience="charity" />;
}
function AdminRequest({ id }: { id: string }) {
  return <Loaded query={useAdminRequest(id)} audience="admin" />;
}

const views = { donor: DonorRequest, charity: CharityRequest, admin: AdminRequest };

export default function RequestDetailPage({ audience }: { audience: Audience }) {
  const { id = '' } = useParams();
  const View = views[audience];
  return <View key={audience} id={id} />;
}
