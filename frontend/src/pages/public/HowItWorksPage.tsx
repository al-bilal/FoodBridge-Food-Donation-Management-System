import { ButtonLink } from '../../components/Button';
import { PageHeader, Panel } from '../../components/Page';
import { DonationBadge, RequestBadge } from '../../components/StatusBadge';
import type { DonationStatus, RequestStatus } from '../../api/types';

const donationStages: [DonationStatus, string][] = [
  ['available', 'Listed and nothing has been reserved yet.'],
  ['partially_requested', 'Some of the quantity is reserved by approved requests.'],
  ['fully_requested', 'All of it is reserved and waiting to be collected.'],
  ['completed', 'All of it has been handed over.'],
  ['expired', 'Past its expiry date, or withdrawn. It can no longer be requested.'],
];

const requestStages: [RequestStatus, string][] = [
  ['pending', 'Sent by a charity and waiting for review. No food is reserved yet.'],
  ['approved', 'The quantity is reserved. Pickup details become visible.'],
  ['rejected', 'Declined with a reason, or closed because not enough food remained.'],
  ['completed', 'The food has been collected.'],
];

export default function HowItWorksPage() {
  return (
    <div className="prose">
      <PageHeader title="How it works" />
      <p>
        Donors list food, charities request it, and an administrator reviews each request.
        Quantities are tracked precisely: from 30 meals, approving requests for 10 and 15 leaves
        exactly 5.
      </p>

      <h2>The life of a donation</h2>
      <Panel flush>
        <ul className="list">
          {donationStages.map(([status, text]) => (
            <li key={status} className="row">
              <span className="muted small">{text}</span>
              <DonationBadge status={status} />
            </li>
          ))}
        </ul>
      </Panel>

      <h2>The life of a request</h2>
      <Panel flush>
        <ul className="list">
          {requestStages.map(([status, text]) => (
            <li key={status} className="row">
              <span className="muted small">{text}</span>
              <RequestBadge status={status} />
            </li>
          ))}
        </ul>
      </Panel>

      <h2>Rules that protect everyone</h2>
      <ul>
        <li>You cannot request more than is available.</li>
        <li>A request cannot be approved twice.</li>
        <li>Rejecting a request does not reduce the available quantity.</li>
        <li>A donation can be edited only while nobody has requested it.</li>
      </ul>
      <div className="hero-actions">
        <ButtonLink to="/register">Create an account</ButtonLink>
        <ButtonLink to="/login" variant="secondary">
          Sign in
        </ButtonLink>
      </div>
    </div>
  );
}
