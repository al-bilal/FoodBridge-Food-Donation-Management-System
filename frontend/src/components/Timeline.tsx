import type { TimelineEvent } from '../api/types';
import { formatDateTime } from '../lib/format';

export function Timeline({ events }: { events: TimelineEvent[] }) {
  if (events.length === 0) return <p className="muted small">Nothing has happened yet.</p>;
  return (
    <ol className="timeline">
      {events.map((event, index) => (
        <li key={`${event.at}-${event.action}-${index}`}>
          {event.message}
          <time dateTime={event.at}>{formatDateTime(event.at)}</time>
        </li>
      ))}
    </ol>
  );
}
