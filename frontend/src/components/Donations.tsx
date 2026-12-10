// Presentation of donations. Quantities, statuses and permitted actions all come
// from the API; nothing here re-implements a business rule.
import { Link } from 'react-router';
import type { Donation } from '../api/types';
import { expiryLabel, formatAmount, formatDate, formatNumber, isUrgent } from '../lib/format';
import { DonationBadge } from './StatusBadge';

export function ExpiryText({ daysLeft, closed }: { daysLeft: number; closed?: boolean }) {
  return (
    <span className={!closed && isUrgent(daysLeft) ? 'urgent' : undefined}>
      {expiryLabel(daysLeft)}
    </span>
  );
}

export function QuantityMeter({ donation }: { donation: Donation }) {
  const { quantity, delivered_quantity: delivered, unit } = donation;
  const reserved = donation.allocated_quantity - delivered;
  const rest = quantity - donation.allocated_quantity;
  const share = (amount: number) => `${(amount / quantity) * 100}%`;
  const restLabel = donation.status === 'expired' ? 'not claimed' : 'still available';
  return (
    <figure>
      <div className="meter" aria-hidden="true">
        {delivered > 0 && <span className="meter-delivered" style={{ width: share(delivered) }} />}
        {reserved > 0 && <span className="meter-reserved" style={{ width: share(reserved) }} />}
      </div>
      <figcaption className="meter-legend">
        <span>
          <i className="swatch meter-delivered" aria-hidden="true" />
          {formatAmount(delivered, unit)} handed over
        </span>
        <span>
          <i className="swatch meter-reserved" aria-hidden="true" />
          {formatAmount(reserved, unit)} reserved
        </span>
        <span>
          <i className="swatch" aria-hidden="true" />
          {formatAmount(rest, unit)} {restLabel}
        </span>
      </figcaption>
    </figure>
  );
}

export function DonationTable({
  donations,
  basePath,
  showDonor = false,
}: {
  donations: Donation[];
  basePath: string;
  showDonor?: boolean;
}) {
  return (
    <div className="table-wrap">
      <table className="table responsive">
        <thead>
          <tr>
            <th scope="col">Food</th>
            {showDonor && <th scope="col">Donor</th>}
            <th scope="col">Status</th>
            <th scope="col" className="align-right">
              Available
            </th>
            <th scope="col">Expiry</th>
            <th scope="col" className="align-right">
              Requests
            </th>
          </tr>
        </thead>
        <tbody>
          {donations.map((donation) => (
            <tr key={donation.id}>
              <td>
                <Link className="table-primary" to={`${basePath}/${donation.id}`}>
                  {donation.food_name}
                </Link>
                <span className="table-sub">{donation.category_label}</span>
              </td>
              {showDonor && (
                <td data-label="Donor">
                  <span>
                    {donation.donor.name}
                    <span className="table-sub">{donation.donor.city}</span>
                  </span>
                </td>
              )}
              <td data-label="Status">
                <DonationBadge status={donation.status} />
              </td>
              <td data-label="Available" className="align-right num">
                <span>
                  {formatNumber(donation.available_quantity)} of{' '}
                  {formatAmount(donation.quantity, donation.unit)}
                </span>
              </td>
              <td data-label="Expiry">
                <span>
                  {formatDate(donation.expiry_date)}
                  <span className="table-sub">
                    <ExpiryText
                      daysLeft={donation.days_until_expiry}
                      closed={['completed', 'expired'].includes(donation.status)}
                    />
                  </span>
                </span>
              </td>
              <td data-label="Requests" className="align-right num">
                <span>
                  {donation.request_count}
                  {donation.pending_request_count > 0 && (
                    <span className="table-sub">{donation.pending_request_count} pending</span>
                  )}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function FoodCard({ donation }: { donation: Donation }) {
  return (
    <Link className="food-card" to={`/charity/donations/${donation.id}`}>
      <div className="food-card-head">
        <div>
          <h3>{donation.food_name}</h3>
          <p className="muted small">{donation.category_label}</p>
        </div>
        <DonationBadge status={donation.status} />
      </div>
      <p>
        <span className="food-amount">
          {formatAmount(donation.available_quantity, donation.unit)}
        </span>{' '}
        <span className="muted small">available</span>
      </p>
      <div className="row-meta">
        <span>
          {donation.donor.name}, {donation.donor.city}
        </span>
        <ExpiryText daysLeft={donation.days_until_expiry} />
      </div>
    </Link>
  );
}

export function DonationList({ donations, basePath }: { donations: Donation[]; basePath: string }) {
  return (
    <ul className="list">
      {donations.map((donation) => (
        <li key={donation.id}>
          <Link className="row" to={`${basePath}/${donation.id}`}>
            <div>
              <div className="row-title">{donation.food_name}</div>
              <div className="row-meta">
                <span>{formatAmount(donation.available_quantity, donation.unit)} available</span>
                <ExpiryText daysLeft={donation.days_until_expiry} />
              </div>
            </div>
            <DonationBadge status={donation.status} />
          </Link>
        </li>
      ))}
    </ul>
  );
}
