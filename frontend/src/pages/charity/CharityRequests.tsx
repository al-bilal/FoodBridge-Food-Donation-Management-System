// "My requests" lists what is still in progress; "History" what is finished.
import { useAppConfig, useCharityRequests } from '../../api/queries';
import { ButtonLink } from '../../components/Button';
import { EmptyState, QueryView } from '../../components/Feedback';
import { SearchBox, Tabs } from '../../components/Filters';
import { PageHeader, Panel } from '../../components/Page';
import { RequestTable } from '../../components/Requests';
import { useFilters } from '../../components/useFilters';

const tabValues = {
  active: ['pending', 'approved'],
  history: ['completed', 'rejected'],
};

export default function CharityRequests({ scope }: { scope: 'active' | 'history' }) {
  const filters = useFilters();
  const config = useAppConfig();
  const history = scope === 'history';
  const status = filters.get('status');
  const q = filters.get('q');
  // A status from a dashboard link may belong to the other scope, so a chosen status wins.
  const query = useCharityRequests({ scope: status ? 'all' : scope, status, q });
  const statuses = (config.data?.request_statuses ?? []).filter((choice) =>
    tabValues[scope].includes(choice.value),
  );

  return (
    <>
      <PageHeader
        title={history ? 'Request history' : 'My requests'}
        description={
          history
            ? 'Collected and declined requests.'
            : 'Requests under review or waiting to be collected.'
        }
        actions={<ButtonLink to="/charity/browse">Find food</ButtonLink>}
      />
      <Tabs
        label="Request status"
        value={status}
        tabs={[{ value: '', label: 'All' }, ...statuses]}
        onChange={(value) => filters.set('status', value)}
      />
      <div className="toolbar">
        <SearchBox
          key={scope}
          label="Search by food or donor"
          value={q}
          onChange={(value) => filters.set('q', value)}
        />
      </div>
      <QueryView query={query}>
        {(requests) => (
          <Panel flush>
            {requests.length ? (
              <RequestTable requests={requests} audience="charity" />
            ) : (
              <EmptyState
                title={history ? 'No history here' : 'No requests here'}
                action={
                  !history && <ButtonLink to="/charity/browse">Browse available food</ButtonLink>
                }
              >
                Nothing matches this view at the moment.
              </EmptyState>
            )}
          </Panel>
        )}
      </QueryView>
    </>
  );
}
