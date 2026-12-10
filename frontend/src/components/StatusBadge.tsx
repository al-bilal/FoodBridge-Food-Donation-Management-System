import {
  CheckCircle,
  CircleHalf,
  Clock,
  HourglassMedium,
  Leaf,
  Package,
  Prohibit,
  XCircle,
  type Icon,
} from '@phosphor-icons/react';
import type { DonationStatus, RequestStatus } from '../api/types';

type Style = { tone: string; icon: Icon; label: string };

const donationStyles: Record<DonationStatus, Style> = {
  available: { tone: 'ok', icon: Leaf, label: 'Available' },
  partially_requested: { tone: 'warn', icon: CircleHalf, label: 'Partially Requested' },
  fully_requested: { tone: 'info', icon: Package, label: 'Fully Requested' },
  completed: { tone: 'done', icon: CheckCircle, label: 'Completed' },
  expired: { tone: 'bad', icon: Clock, label: 'Expired' },
};

const requestStyles: Record<RequestStatus, Style> = {
  pending: { tone: 'warn', icon: HourglassMedium, label: 'Pending' },
  approved: { tone: 'info', icon: CheckCircle, label: 'Approved' },
  rejected: { tone: 'bad', icon: XCircle, label: 'Rejected' },
  completed: { tone: 'done', icon: CheckCircle, label: 'Completed' },
};

function Badge({ tone, icon: Glyph, label }: Style) {
  return (
    <span className={`badge tone-${tone}`}>
      <Glyph size={13} weight="fill" aria-hidden="true" />
      {label}
    </span>
  );
}

export const DonationBadge = ({ status }: { status: DonationStatus }) => (
  <Badge {...donationStyles[status]} />
);

export const RequestBadge = ({ status, auto }: { status: RequestStatus; auto?: boolean }) => (
  <Badge
    {...requestStyles[status]}
    {...(auto ? { label: 'Closed automatically', icon: Prohibit, tone: 'done' } : {})}
  />
);
