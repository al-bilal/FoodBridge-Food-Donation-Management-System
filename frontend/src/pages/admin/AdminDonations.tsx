import { useAdminDonations, useAppConfig } from '../../api/queries';
import { DonationTable } from '../../components/Donations';
import { EmptyState, QueryView } from '../../components/Feedback';
import { FilterSelect, SearchBox, Tabs } from '../../components/Filters';
import { PageHeader, Panel } from '../../components/Page';
import { useFilters } from '../../components/useFilters';

export default function AdminDonations() {
  const filters = useFilters();
  const config = useAppConfig();
  const status = filters.get('status');
  const q = filters.get('q');
  const category = filters.get('category');
  const query = useAdminDonations({ status, q, category });
  return (
    <>
      <PageHeader title="Donations" description="Every listing, in every status." />
      <Tabs
        label="Donation status"
        value={status}
        tabs={[{ value: '', label: 'All' }, ...(config.data?.donation_statuses ?? [])]}
        onChange={(value) => filters.set('status', value)}
      />
      <div className="toolbar">
        <SearchBox
          label="Search by food or donor"
          value={q}
          onChange={(value) => filters.set('q', value)}
        />
        <FilterSelect
          label="Category"
          all="All categories"
          value={category}
          choices={config.data?.categories ?? []}
          onChange={(value) => filters.set('category', value)}
        />
      </div>
      <QueryView query={query}>
        {(donations) => (
          <Panel flush>
            {donations.length ? (
              <DonationTable donations={donations} basePath="/admin/donations" showDonor />
            ) : (
              <EmptyState title="No donations match">Try a different filter.</EmptyState>
            )}
          </Panel>
        )}
      </QueryView>
    </>
  );
}
