import { useParams } from 'react-router';
import { useAdminUser } from '../../api/queries';
import { DonationTable } from '../../components/Donations';
import { EmptyState, QueryView } from '../../components/Feedback';
import { Facts, PageHeader, Panel } from '../../components/Page';
import { RequestTable } from '../../components/Requests';
import { formatDate, toIsoDate } from '../../lib/format';

export default function AdminUserDetail() {
  const { id = '' } = useParams();
  const query = useAdminUser(id);
  return (
    <QueryView query={query} lines={8}>
      {({ user, donations, requests }) => {
        const facts: [string, string][] = [
          ['Role', user.role_label],
          ['Email', user.email],
          ['Phone', user.phone || '—'],
          ['City', user.city || '—'],
          ['Address', user.address || '—'],
          ['Joined', formatDate(toIsoDate(new Date(user.created_at)))],
        ];
        if (user.donor_type_label) facts.push(['Donor type', user.donor_type_label]);
        if (user.registration_number) {
          facts.push(['Registration number', user.registration_number]);
        }
        return (
          <>
            <PageHeader title={user.name} back={{ to: '/admin/users', label: 'Users' }} />
            <div className="stack">
              <Panel title="Profile">
                <Facts items={facts} />
              </Panel>
              {user.role === 'donor' && (
                <Panel title="Donations" flush>
                  {donations.length ? (
                    <DonationTable donations={donations} basePath="/admin/donations" />
                  ) : (
                    <EmptyState title="No donations yet" />
                  )}
                </Panel>
              )}
              {user.role !== 'administrator' && (
                <Panel title={user.role === 'donor' ? 'Requests received' : 'Requests made'} flush>
                  {requests.length ? (
                    <RequestTable requests={requests} audience="admin" />
                  ) : (
                    <EmptyState title="No requests yet" />
                  )}
                </Panel>
              )}
            </div>
          </>
        );
      }}
    </QueryView>
  );
}
