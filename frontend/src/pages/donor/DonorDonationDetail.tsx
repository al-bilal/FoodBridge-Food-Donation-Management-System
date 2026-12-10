import { useParams } from 'react-router';
import { useDonorDonation } from '../../api/queries';
import { DonationActions } from '../../components/DonationActions';
import { EmptyState, QueryView } from '../../components/Feedback';
import { PageHeader, Panel } from '../../components/Page';
import { RequestList } from '../../components/Requests';
import { Timeline } from '../../components/Timeline';
import { DonationSummary } from '../shared/DonationSummary';

export default function DonorDonationDetail() {
  const { id = '' } = useParams();
  const query = useDonorDonation(id);
  return (
    <QueryView query={query} lines={8}>
      {(donation) => (
        <>
          <PageHeader
            title={donation.food_name}
            back={{ to: '/donor/donations', label: 'My donations' }}
            actions={<DonationActions donation={donation} scope="donor" />}
          />
          <div className="columns">
            <div className="stack">
              <DonationSummary donation={donation} />
              <Panel title="Requests for this food" flush>
                {donation.requests.length ? (
                  <RequestList requests={donation.requests} audience="donor" />
                ) : (
                  <EmptyState title="No requests yet">
                    Charities can see this donation while it is available.
                  </EmptyState>
                )}
              </Panel>
            </div>
            <Panel title="History">
              <Timeline events={donation.timeline} />
            </Panel>
          </div>
        </>
      )}
    </QueryView>
  );
}
