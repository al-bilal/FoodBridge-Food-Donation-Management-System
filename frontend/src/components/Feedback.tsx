import { CheckCircle, Info, Tray, Warning, WarningCircle } from '@phosphor-icons/react';
import type { UseQueryResult } from '@tanstack/react-query';
import type { ReactNode } from 'react';
import { ApiError } from '../api/client';
import { Button } from './Button';

const alertIcons = {
  error: WarningCircle,
  success: CheckCircle,
  info: Info,
  warning: Warning,
};

export function Alert({
  kind = 'error',
  children,
}: {
  kind?: keyof typeof alertIcons;
  children: ReactNode;
}) {
  const Icon = alertIcons[kind];
  return (
    <div className={`alert alert-${kind}`} role={kind === 'error' ? 'alert' : 'status'}>
      <Icon size={18} weight="fill" aria-hidden="true" />
      <div>{children}</div>
    </div>
  );
}

export function EmptyState({
  title,
  children,
  action,
}: {
  title: string;
  children?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className="empty">
      <Tray size={32} aria-hidden="true" />
      <h3>{title}</h3>
      {children && <p>{children}</p>}
      {action}
    </div>
  );
}

export function Skeleton({ lines = 4 }: { lines?: number }) {
  return (
    <div className="skeleton" role="status">
      <span className="sr-only">Loading…</span>
      {Array.from({ length: lines }, (_, index) => (
        <span key={index} aria-hidden="true" />
      ))}
    </div>
  );
}

/** Loading and error handling for a query, in one place. */
export function QueryView<T>({
  query,
  lines,
  children,
}: {
  query: UseQueryResult<T>;
  lines?: number;
  children: (data: T) => ReactNode;
}) {
  if (query.data !== undefined) return <>{children(query.data)}</>;
  if (query.isError) {
    const missing = query.error instanceof ApiError && [403, 404].includes(query.error.status);
    return (
      <div className="panel">
        <EmptyState
          title={missing ? 'Not available' : 'We could not load this'}
          action={
            !missing && (
              <Button variant="secondary" onClick={() => void query.refetch()}>
                Try again
              </Button>
            )
          }
        >
          {query.error.message}
        </EmptyState>
      </div>
    );
  }
  return (
    <div className="panel">
      <Skeleton lines={lines} />
    </div>
  );
}
