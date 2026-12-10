import { Buildings, HandHeart, ShieldCheck } from '@phosphor-icons/react';
import { usePublicDonations, usePublicImpact } from '../../api/queries';
import { ButtonLink } from '../../components/Button';
import { ExpiryText } from '../../components/Donations';
import { EmptyState, QueryView } from '../../components/Feedback';
import { usePageTitle } from '../../components/usePageTitle';
import { formatNumber } from '../../lib/format';
import { ImpactFigures } from './ImpactFigures';

export default function LandingPage() {
  usePageTitle('Food donation management');
  const latest = usePublicDonations();
  const impact = usePublicImpact();

  return (
    <>
      <section className="hero">
        <div>
          <h1>
            Good food should reach a <em>plate</em>, not a bin.
          </h1>
          <p className="hero-text">
            FoodBridge lets restaurants, shops and households list surplus food, and lets registered
            charities request exactly what they can use, before it expires.
          </p>
          <div className="hero-actions">
            <ButtonLink to="/register?role=donor" size="lg" variant="accent">
              Donate food
            </ButtonLink>
            <ButtonLink to="/register?role=charity" size="lg" variant="secondary">
              Register a charity
            </ButtonLink>
          </div>
        </div>

        <div className="board">
          <div className="board-title">
            <h2>Open right now</h2>
            {impact.data && (
              <span className="muted small num">
                {formatNumber(impact.data.open_donations)} donations
              </span>
            )}
          </div>
          <QueryView query={latest} lines={5}>
            {(donations) =>
              donations.length === 0 ? (
                <EmptyState title="Nothing is listed at the moment">
                  New donations appear here as soon as donors add them.
                </EmptyState>
              ) : (
                <ul className="list">
                  {donations.slice(0, 5).map((item) => (
                    <li key={item.id} className="row">
                      <div>
                        <div className="row-title">{item.food_name}</div>
                        <div className="row-meta">
                          <span>
                            {item.donor_type_label}, {item.city}
                          </span>
                          <ExpiryText daysLeft={item.days_until_expiry} />
                        </div>
                      </div>
                      <strong className="num">{item.available_label}</strong>
                    </li>
                  ))}
                </ul>
              )
            }
          </QueryView>
        </div>
      </section>

      <section aria-labelledby="impact-title">
        <h2 id="impact-title" className="sr-only">
          Impact so far
        </h2>
        <ImpactFigures />
      </section>

      <section className="section">
        <h2>From surplus to served</h2>
        <p className="section-intro">
          Every donation has a visible status, and every request is reviewed before food is
          promised.
        </p>
        <ol className="steps">
          <li>
            <h3>A donor lists food</h3>
            <p>Name, category, quantity and expiry date. It takes about a minute.</p>
          </li>
          <li>
            <h3>A charity requests a share</h3>
            <p>Charities search what is available and ask only for what they can use.</p>
          </li>
          <li>
            <h3>An administrator approves</h3>
            <p>The quantity is reserved, never beyond what is really there.</p>
          </li>
          <li>
            <h3>Food is collected</h3>
            <p>Contact details are shared, the handover is confirmed and recorded.</p>
          </li>
        </ol>
      </section>

      <section className="section">
        <h2>Built for each side of the handover</h2>
        <div className="role-list">
          <div>
            <h3>
              <Buildings size={22} aria-hidden="true" />
              Donors
            </h3>
            <ul>
              <li>List and update donations</li>
              <li>See who has asked for your food</li>
              <li>Keep a record of every handover</li>
            </ul>
          </div>
          <div>
            <h3>
              <HandHeart size={22} aria-hidden="true" />
              Charities
            </h3>
            <ul>
              <li>Search by food and filter by category</li>
              <li>Request a quantity and follow its status</li>
              <li>See pickup details once approved</li>
            </ul>
          </div>
          <div>
            <h3>
              <ShieldCheck size={22} aria-hidden="true" />
              Administrators
            </h3>
            <ul>
              <li>Approve, reject and complete requests</li>
              <li>Remove invalid or spoiled listings</li>
              <li>Review reports and export records</li>
            </ul>
          </div>
        </div>
      </section>
    </>
  );
}
