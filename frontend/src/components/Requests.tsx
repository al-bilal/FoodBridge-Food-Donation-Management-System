import { Link } from 'react-router';
import type { FoodRequest } from '../api/types';
import { formatDateTime, timeAgo } from '../lib/format';
import { ReviewActions } from './ReviewActions';
import { RequestBadge } from './StatusBadge';

/** Whose name matters depends on who is looking. */
type Audience = 'donor' | 'charity' | 'admin';

export function RequestTable({
  requests,
  audience,
}: {
  requests: FoodRequest[];
  audience: Audience;
}) {
  return (
    <div className="table-wrap">
      <table className="table responsive">
        <thead>
          <tr>
            <th scope="col">Request</th>
            {audience !== 'charity' && <th scope="col">Charity</th>}
            {audience !== 'donor' && <th scope="col">Donor</th>}
            <th scope="col">Quantity</th>
            <th scope="col">Status</th>
            <th scope="col">Requested</th>
            {audience === 'admin' && (
              <th scope="col" className="align-right">
                <span className="sr-only">Actions</span>
              </th>
            )}
          </tr>
        </thead>
        <tbody>
          {requests.map((request) => (
            <tr key={request.id}>
              <td>
                <Link className="table-primary" to={`/${audience}/requests/${request.id}`}>
                  {request.food_name}
                </Link>
                <span className="table-sub">{request.id}</span>
              </td>
              {audience !== 'charity' && <td data-label="Charity">{request.charity.name}</td>}
              {audience !== 'donor' && <td data-label="Donor">{request.donor.name}</td>}
              <td data-label="Quantity" className="num">
                {request.quantity_label}
              </td>
              <td data-label="Status">
                <RequestBadge status={request.status} auto={request.closed_automatically} />
              </td>
              <td data-label="Requested">{formatDateTime(request.created_at)}</td>
              {audience === 'admin' && (
                <td data-label="">
                  <ReviewActions request={request} />
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function RequestList({
  requests,
  audience,
}: {
  requests: FoodRequest[];
  audience: Audience;
}) {
  return (
    <ul className="list">
      {requests.map((request) => (
        <li key={request.id}>
          <Link className="row" to={`/${audience}/requests/${request.id}`}>
            <div>
              <div className="row-title">
                {request.quantity_label} · {request.food_name}
              </div>
              <div className="row-meta">
                <span>{audience === 'charity' ? request.donor.name : request.charity.name}</span>
                <span>{timeAgo(request.created_at)}</span>
              </div>
            </div>
            <RequestBadge status={request.status} auto={request.closed_automatically} />
          </Link>
        </li>
      ))}
    </ul>
  );
}
