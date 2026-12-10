// The core facts about one donation, used by the donor, charity and admin views.
import { EnvelopeSimple, MapPin, Phone } from '@phosphor-icons/react';
import type { Contact, DonationDetail } from '../../api/types';
import { ExpiryText, QuantityMeter } from '../../components/Donations';
import { Alert } from '../../components/Feedback';
import { Facts, Panel } from '../../components/Page';
import { DonationBadge } from '../../components/StatusBadge';
import { formatAmount, formatDate } from '../../lib/format';

export function ContactCard({
  title,
  contact,
  pickup,
}: {
  title: string;
  contact: Contact;
  pickup?: string | null;
}) {
  return (
    <Panel title={title}>
      <div className="contact small">
        <strong>{contact.name}</strong>
        {contact.phone && (
          <a href={`tel:${contact.phone.replace(/\s/g, '')}`} className="row-meta">
            <Phone size={16} aria-hidden="true" />
            {contact.phone}
          </a>
        )}
        <a href={`mailto:${contact.email}`} className="row-meta">
          <EnvelopeSimple size={16} aria-hidden="true" />
          {contact.email}
        </a>
        {(pickup || contact.address) && (
          <span className="row-meta">
            <MapPin size={16} aria-hidden="true" />
            {pickup || contact.address}
          </span>
        )}
      </div>
    </Panel>
  );
}

export function DonationSummary({ donation }: { donation: DonationDetail }) {
  const closed = donation.status === 'completed' || donation.status === 'expired';
  return (
    <Panel title="Details" actions={<DonationBadge status={donation.status} />}>
      <div className="stack">
        {donation.expiry_note && (
          <Alert kind="warning">This food was withdrawn: {donation.expiry_note}</Alert>
        )}
        <QuantityMeter donation={donation} />
        <Facts
          items={[
            ['Total quantity', formatAmount(donation.quantity, donation.unit)],
            ['Category', donation.category_label],
            ['Donation date', formatDate(donation.donation_date)],
            [
              'Expiry date',
              <>
                {formatDate(donation.expiry_date)}
                <span className="table-sub">
                  <ExpiryText daysLeft={donation.days_until_expiry} closed={closed} />
                </span>
              </>,
            ],
            ['Donor', `${donation.donor.name} (${donation.donor.detail})`],
            ['City', donation.donor.city],
            ['Reference', donation.id],
          ]}
        />
        {donation.description && <p>{donation.description}</p>}
        {donation.pickup_address && (
          <p className="small">
            <strong>Pickup:</strong> {donation.pickup_address}
          </p>
        )}
      </div>
    </Panel>
  );
}
