import { useAppConfig, useDonorRequests } from '../../api/queries';
import { EmptyState, QueryView } from '../../components/Feedback';
import { SearchBox, Tabs } from '../../components/Filters';
import { PageHeader, Panel } from '../../components/Page';
import { RequestTable } from '../../components/Requests';
import { useFilters } from '../../components/useFilters';

export default function DonorRequests() {
  const filters = useFilters();
  const config = useAppConfig();
  const status = filters.get('status');
  const q = filters.get('q');
  const query = useDonorRequests({ status, q });
  return (
    <>
      <PageHeader
        title="Incoming requests"
        description="Requests charities have made for your food. An administrator reviews them."
      />
      <Tabs
        label="Request status"
        value={status}
        tabs={[{ value: '', label: 'All' }, ...(config.data?.request_statuses ?? [])]}
        onChange={(value) => filters.set('status', value)}
      />
      <div className="toolbar">
        <SearchBox
          label="Search by food or charity"
          value={q}
          onChange={(value) => filters.set('q', value)}
        />
      </div>
      <QueryView query={query}>
        {(requests) => (
          <Panel flush>
            {requests.length ? (
              <RequestTable requests={requests} audience="donor" />
            ) : (
              <EmptyState title="No requests here">
                Nothing matches this view at the moment.
              </EmptyState>
            )}
          </Panel>
        )}
      </QueryView>
    </>
  );
}
