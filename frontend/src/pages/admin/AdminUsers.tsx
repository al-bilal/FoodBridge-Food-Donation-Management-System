import { Link } from 'react-router';
import { useAdminUsers } from '../../api/queries';
import { EmptyState, QueryView } from '../../components/Feedback';
import { SearchBox, Tabs } from '../../components/Filters';
import { PageHeader, Panel } from '../../components/Page';
import { useFilters } from '../../components/useFilters';
import { formatDate, toIsoDate } from '../../lib/format';

const roles = [
  { value: '', label: 'All' },
  { value: 'donor', label: 'Donors' },
  { value: 'charity', label: 'Charities' },
  { value: 'administrator', label: 'Administrators' },
];

export default function AdminUsers() {
  const filters = useFilters();
  const role = filters.get('role');
  const q = filters.get('q');
  const query = useAdminUsers({ role, q });
  return (
    <>
      <PageHeader title="Users" description="Everyone registered on FoodBridge." />
      <Tabs label="Role" value={role} tabs={roles} onChange={(v) => filters.set('role', v)} />
      <div className="toolbar">
        <SearchBox
          label="Search by name, email or city"
          value={q}
          onChange={(value) => filters.set('q', value)}
        />
      </div>
      <QueryView query={query}>
        {(users) => (
          <Panel flush>
            {users.length ? (
              <div className="table-wrap">
                <table className="table responsive">
                  <thead>
                    <tr>
                      <th scope="col">Name</th>
                      <th scope="col">Role</th>
                      <th scope="col">City</th>
                      <th scope="col">Phone</th>
                      <th scope="col">Joined</th>
                    </tr>
                  </thead>
                  <tbody>
                    {users.map((user) => (
                      <tr key={user.id}>
                        <td>
                          <Link className="table-primary" to={`/admin/users/${user.id}`}>
                            {user.name}
                          </Link>
                          <span className="table-sub">{user.email}</span>
                        </td>
                        <td data-label="Role">{user.role_label}</td>
                        <td data-label="City">{user.city || '—'}</td>
                        <td data-label="Phone">{user.phone || '—'}</td>
                        <td data-label="Joined">
                          {formatDate(toIsoDate(new Date(user.created_at)))}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <EmptyState title="No users match">Try a different search or role.</EmptyState>
            )}
          </Panel>
        )}
      </QueryView>
    </>
  );
}
