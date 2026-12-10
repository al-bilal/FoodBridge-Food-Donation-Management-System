import { Link } from 'react-router';
import { useDashboard } from '../../api/queries';
import type { AdminDashboard as Data } from '../../api/types';
import { ButtonLink } from '../../components/Button';
import { DonationList } from '../../components/Donations';
import { EmptyState, QueryView } from '../../components/Feedback';
import { PageHeader, Panel, Stat } from '../../components/Page';
import { RequestTable } from '../../components/Requests';
import { formatNumber, timeAgo } from '../../lib/format';

const roleNouns: Record<string, [one: string, many: string]> = {
  donor: ['donor', 'donors'],
  charity: ['charity', 'charities'],
  administrator: ['administrator', 'administrators'],
};

export default function AdminDashboard() {
  const query = useDashboard<Data>();
  return (
    <>
      <PageHeader
        title="Dashboard"
        description="What needs a decision today."
        actions={
          <ButtonLink to="/admin/reports" variant="secondary">
            View reports
          </ButtonLink>
        }
      />
      <QueryView query={query} lines={10}>
        {(data) => (
          <div className="stack">
            <div className="stat-row">
              <Stat
                label="Awaiting review"
                value={data.awaiting_review.length}
                to="/admin/requests?status=pending"
              />
              <Stat
                label="Awaiting handover"
                value={data.awaiting_handover.length}
                to="/admin/requests?status=approved"
              />
              <Stat
                label="Donations"
                value={formatNumber(data.overview.total_donations)}
                to="/admin/donations"
              />
              <Stat
                label="Users"
                value={formatNumber(data.overview.total_users)}
                note={data.overview.users_by_role
                  .map(
                    (role) =>
                      `${role.count} ${roleNouns[role.value]?.[role.count === 1 ? 0 : 1] ?? role.label}`,
                  )
                  .join(' · ')}
                to="/admin/users"
              />
            </div>

            <Panel title="Requests awaiting review" flush>
              {data.awaiting_review.length ? (
                <RequestTable requests={data.awaiting_review} audience="admin" />
              ) : (
                <EmptyState title="All caught up">No request is waiting for a decision.</EmptyState>
              )}
            </Panel>

            <Panel title="Approved, waiting to be collected" flush>
              {data.awaiting_handover.length ? (
                <RequestTable requests={data.awaiting_handover} audience="admin" />
              ) : (
                <EmptyState title="No handovers outstanding" />
              )}
            </Panel>

            <div className="columns columns-even">
              <Panel title="Expiring soon" flush>
                {data.expiring_soon.length ? (
                  <DonationList donations={data.expiring_soon} basePath="/admin/donations" />
                ) : (
                  <EmptyState title="Nothing about to expire" />
                )}
              </Panel>
              <Panel title="Recent activity" flush>
                {data.recent_activity.length ? (
                  <ul className="list">
                    {data.recent_activity.map((item, index) => (
                      <li key={`${item.subject_id}-${item.at}-${index}`}>
                        <Link
                          className="row"
                          to={`/admin/${item.subject_type}s/${item.subject_id}`}
                        >
                          <div>
                            <div className="small">{item.message}</div>
                            <div className="row-meta">
                              <span>{item.subject_label}</span>
                              <span>{timeAgo(item.at)}</span>
                            </div>
                          </div>
                        </Link>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <EmptyState title="No activity yet" />
                )}
              </Panel>
            </div>
          </div>
        )}
      </QueryView>
    </>
  );
}
