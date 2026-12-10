import { Plus } from '@phosphor-icons/react';
import { useAppConfig, useDonorDonations } from '../../api/queries';
import { ButtonLink } from '../../components/Button';
import { DonationTable } from '../../components/Donations';
import { EmptyState, QueryView } from '../../components/Feedback';
import { FilterSelect, SearchBox } from '../../components/Filters';
import { PageHeader, Panel } from '../../components/Page';
import { useFilters } from '../../components/useFilters';

const sorts = [
  { value: 'newest', label: 'Newest first' },
  { value: 'expiry', label: 'Expiring first' },
  { value: 'quantity', label: 'Largest quantity' },
  { value: 'name', label: 'Name (A–Z)' },
];

/** "My donations" shows open listings; "History" shows completed and expired ones. */
export default function DonorDonations({ scope }: { scope: 'active' | 'history' }) {
  const filters = useFilters();
  const config = useAppConfig();
  const history = scope === 'history';
  const q = filters.get('q');
  const category = filters.get('category');
  const sort = filters.get('sort', 'newest');
  const query = useDonorDonations({ scope, q, category, sort });

  return (
    <>
      <PageHeader
        title={history ? 'Donation history' : 'My donations'}
        description={
          history
            ? 'Donations that were fully handed over or expired.'
            : 'Listings that are still in progress.'
        }
        actions={
          <ButtonLink to="/donor/donations/new" variant="accent">
            <Plus size={16} aria-hidden="true" />
            New donation
          </ButtonLink>
        }
      />
      <div className="toolbar">
        <SearchBox
          key={scope}
          label="Search by food name"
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
        <FilterSelect
          label="Sort"
          value={sort}
          choices={sorts}
          onChange={(value) => filters.set('sort', value)}
        />
      </div>
      <QueryView query={query}>
        {(donations) => (
          <Panel flush>
            {donations.length ? (
              <DonationTable donations={donations} basePath="/donor/donations" />
            ) : q || category ? (
              <EmptyState title="No donations match">
                Try a different search or category.
              </EmptyState>
            ) : history ? (
              <EmptyState title="No history yet">
                Completed and expired donations will be kept here.
              </EmptyState>
            ) : (
              <EmptyState
                title="You have no open donations"
                action={<ButtonLink to="/donor/donations/new">List some food</ButtonLink>}
              >
                Share surplus food before it goes to waste.
              </EmptyState>
            )}
          </Panel>
        )}
      </QueryView>
    </>
  );
}
