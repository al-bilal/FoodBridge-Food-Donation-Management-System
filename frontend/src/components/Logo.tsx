import { Link } from 'react-router';

export function Logo({ to = '/' }: { to?: string }) {
  return (
    <Link className="logo" to={to}>
      <img src="/favicon.svg" alt="" width="32" height="32" />
      FoodBridge
    </Link>
  );
}
