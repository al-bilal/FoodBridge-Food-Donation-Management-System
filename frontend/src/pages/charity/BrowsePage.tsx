import { useAppConfig, useBrowseDonations } from '../../api/queries';
import { Button } from '../../components/Button';
import { FoodCard } from '../../components/Donations';
import { EmptyState, QueryView } from '../../components/Feedback';
import { FilterSelect, SearchBox } from '../../components/Filters';
import { PageHeader } from '../../components/Page';
import { useFilters } from '../../components/useFilters';

const sorts = [
  { value: 'expiry', label: 'Expiring first' },
  { value: 'newest', label: 'Newest first' },
  { value: 'quantity', label: 'Largest quantity' },
  { value: 'name', label: 'Name (A–Z)' },
];

export default function BrowsePage() {
  const filters = useFilters();
  const config = useAppConfig();
  const q = filters.get('q');
  const category = filters.get('category');
  const sort = filters.get('sort', 'expiry');
  const query = useBrowseDonations({ q, category, sort });

  return (
    <>
      <PageHeader title="Browse food" description="Everything you can request right now." />
      <div className="toolbar">
        <SearchBox
          label="Search by food, donor or city"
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
      <QueryView query={query} lines={8}>
        {(donations) =>
          donations.length ? (
            <>
              <p className="muted small result-count" role="status">
                {donations.length} {donations.length === 1 ? 'donation' : 'donations'}
              </p>
              <div className="card-grid">
                {donations.map((donation) => (
                  <FoodCard key={donation.id} donation={donation} />
                ))}
              </div>
            </>
          ) : (
            <div className="panel">
              <EmptyState
                title={
                  q || category ? 'Nothing matches your search' : 'No food is listed right now'
                }
                action={
                  (q || category) && (
                    <Button variant="secondary" onClick={filters.clear}>
                      Clear filters
                    </Button>
                  )
                }
              >
                {q || category
                  ? 'Try another word or category.'
                  : 'Check back soon: donors add listings throughout the day.'}
              </EmptyState>
            </div>
          )
        }
      </QueryView>
    </>
  );
}
