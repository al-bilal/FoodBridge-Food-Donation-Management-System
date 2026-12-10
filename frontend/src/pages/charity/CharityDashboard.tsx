import { MagnifyingGlass } from '@phosphor-icons/react';
import { useDashboard } from '../../api/queries';
import type { CharityDashboard as Data } from '../../api/types';
import { useAuth } from '../../auth/authContext';
import { ButtonLink } from '../../components/Button';
import { DonationList } from '../../components/Donations';
import { EmptyState, QueryView } from '../../components/Feedback';
import { PageHeader, Panel, Stat } from '../../components/Page';
import { RequestList } from '../../components/Requests';

export default function CharityDashboard() {
  const { user } = useAuth();
  const query = useDashboard<Data>();
  return (
    <>
      <PageHeader
        title="Dashboard"
        description={`Welcome back, ${user?.name}.`}
        actions={
          <ButtonLink to="/charity/browse" variant="accent">
            <MagnifyingGlass size={16} aria-hidden="true" />
            Find food
          </ButtonLink>
        }
      />
      <QueryView query={query} lines={8}>
        {(data) => {
          const count = (status: string) =>
            data.request_counts.find((item) => item.value === status)?.count ?? 0;
          return (
            <div className="stack">
              <div className="stat-row">
                <Stat label="Open donations" value={data.open_donations} to="/charity/browse" />
                <Stat
                  label="Requests under review"
                  value={count('pending')}
                  to="/charity/requests?status=pending"
                />
                <Stat
                  label="Ready to collect"
                  value={count('approved')}
                  to="/charity/requests?status=approved"
                />
                <Stat
                  label="Collected"
                  value={count('completed')}
                  note={data.received.map((q) => q.formatted).join(' · ') || 'Nothing yet'}
                  to="/charity/history"
                />
              </div>
              <div className="columns">
                <Panel title="Expiring first" flush>
                  {data.recommended.length ? (
                    <DonationList donations={data.recommended} basePath="/charity/donations" />
                  ) : (
                    <EmptyState title="No food is listed right now">
                      Check back soon: donors add listings throughout the day.
                    </EmptyState>
                  )}
                </Panel>
                <Panel title="Your latest requests" flush>
                  {data.recent_requests.length ? (
                    <RequestList requests={data.recent_requests} audience="charity" />
                  ) : (
                    <EmptyState title="No requests yet">
                      Browse the available food to make your first request.
                    </EmptyState>
                  )}
                </Panel>
              </div>
            </div>
          );
        }}
      </QueryView>
    </>
  );
}
