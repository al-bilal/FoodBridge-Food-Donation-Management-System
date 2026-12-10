import { useParams } from 'react-router';
import { useAdminDonation } from '../../api/queries';
import { DonationActions } from '../../components/DonationActions';
import { EmptyState, QueryView } from '../../components/Feedback';
import { PageHeader, Panel } from '../../components/Page';
import { RequestTable } from '../../components/Requests';
import { Timeline } from '../../components/Timeline';
import { ContactCard, DonationSummary } from '../shared/DonationSummary';

export default function AdminDonationDetail() {
  const { id = '' } = useParams();
  const query = useAdminDonation(id);
  return (
    <QueryView query={query} lines={8}>
      {(donation) => (
        <>
          <PageHeader
            title={donation.food_name}
            back={{ to: '/admin/donations', label: 'Donations' }}
            actions={<DonationActions donation={donation} scope="admin" />}
          />
          <div className="stack">
            <div className="columns">
              <DonationSummary donation={donation} />
              <div className="stack">
                {donation.donor_contact && (
                  <ContactCard title="Donor contact" contact={donation.donor_contact} />
                )}
                <Panel title="History">
                  <Timeline events={donation.timeline} />
                </Panel>
              </div>
            </div>
            <Panel title="Requests for this food" flush>
              {donation.requests.length ? (
                <RequestTable requests={donation.requests} audience="admin" />
              ) : (
                <EmptyState title="No requests yet" />
              )}
            </Panel>
          </div>
        </>
      )}
    </QueryView>
  );
}
