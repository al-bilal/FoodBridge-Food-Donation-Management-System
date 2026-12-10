import { ButtonLink } from '../../components/Button';
import { EmptyState } from '../../components/Feedback';
import { usePageTitle } from '../../components/usePageTitle';

export default function NotFoundPage() {
  usePageTitle('Page not found');
  return (
    <div className="section">
      <h1 className="sr-only">Page not found</h1>
      <EmptyState title="This page does not exist" action={<ButtonLink to="/">Go home</ButtonLink>}>
        The address may be mistyped, or the page has moved.
      </EmptyState>
    </div>
  );
}
