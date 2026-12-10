import { Plus } from '@phosphor-icons/react';
import { useDashboard } from '../../api/queries';
import type { DonorDashboard as Data } from '../../api/types';
import { useAuth } from '../../auth/authContext';
import { ButtonLink } from '../../components/Button';
import { DonationList } from '../../components/Donations';
import { EmptyState, QueryView } from '../../components/Feedback';
import { PageHeader, Panel, Stat } from '../../components/Page';
import { RequestList } from '../../components/Requests';

export default function DonorDashboard() {
  const { user } = useAuth();
  const query = useDashboard<Data>();
  return (
    <>
      <PageHeader
        title="Dashboard"
        description={`Welcome back, ${user?.name}.`}
        actions={
          <ButtonLink to="/donor/donations/new" variant="accent">
            <Plus size={16} aria-hidden="true" />
            New donation
          </ButtonLink>
        }
      />
      <QueryView query={query} lines={8}>
        {(data) => (
          <div className="stack">
            <div className="stat-row">
              <Stat
                label="Active donations"
                value={data.active_donations}
                note={`${data.total_donations} listed in total`}
                to="/donor/donations"
              />
              <Stat
                label="Requests under review"
                value={data.pending_requests}
                to="/donor/requests?status=pending"
              />
              <Stat
                label="Awaiting collection"
                value={data.awaiting_handover}
                to="/donor/requests?status=approved"
              />
              <Stat
                label="Completed handovers"
                value={data.completed_handovers}
                note={data.delivered.map((q) => q.formatted).join(' · ') || 'Nothing yet'}
                to="/donor/requests?status=completed"
              />
            </div>

            <div className="columns">
              <Panel title="Latest requests for your food" flush>
                {data.recent_requests.length ? (
                  <RequestList requests={data.recent_requests} audience="donor" />
                ) : (
                  <EmptyState title="No requests yet">
                    When a charity asks for your food, it appears here.
                  </EmptyState>
                )}
              </Panel>
              <Panel title="Expiring soon" flush>
                {data.expiring_soon.length ? (
                  <DonationList donations={data.expiring_soon} basePath="/donor/donations" />
                ) : (
                  <EmptyState title="Nothing about to expire">
                    Open donations expiring within three days are listed here.
                  </EmptyState>
                )}
              </Panel>
            </div>
          </div>
        )}
      </QueryView>
    </>
  );
}
