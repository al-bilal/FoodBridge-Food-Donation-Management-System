import { ArrowCounterClockwise, DownloadSimple } from '@phosphor-icons/react';
import { useState } from 'react';
import { useAnalytics, useAppConfig, useResetDemo } from '../../api/queries';
import type { Analytics, Leader } from '../../api/types';
import { BarList } from '../../charts/BarList';
import { WeeklyChart } from '../../charts/WeeklyChart';
import { Button } from '../../components/Button';
import { ConfirmDialog } from '../../components/Dialog';
import { EmptyState, QueryView } from '../../components/Feedback';
import { PageHeader, Panel, Stat } from '../../components/Page';
import { useToast } from '../../components/toastContext';
import { formatDateTime, formatHours, formatNumber } from '../../lib/format';

const statusColors: Record<string, string> = {
  available: 'var(--ok-fg)',
  partially_requested: '#b7790f',
  fully_requested: 'var(--info-fg)',
  completed: '#6b7680',
  expired: 'var(--bad-fg)',
};

function Leaders({ title, leaders, noun }: { title: string; leaders: Leader[]; noun: string }) {
  return (
    <Panel title={title} flush>
      {leaders.length ? (
        <div className="table-wrap">
          <table className="table responsive">
            <thead>
              <tr>
                <th scope="col">Name</th>
                <th scope="col" className="align-right">
                  {noun}
                </th>
                <th scope="col" className="align-right">
                  Handovers
                </th>
                <th scope="col">Food handed over</th>
              </tr>
            </thead>
            <tbody>
              {leaders.map((leader) => (
                <tr key={leader.user_id}>
                  <td>
                    <span className="table-primary">{leader.name}</span>
                    <span className="table-sub">{leader.city}</span>
                  </td>
                  <td data-label={noun} className="align-right num">
                    {leader.activity_count}
                  </td>
                  <td data-label="Handovers" className="align-right num">
                    {leader.handover_count}
                  </td>
                  <td data-label="Handed over">
                    {leader.delivered.map((q) => q.formatted).join(', ') || '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <EmptyState title="No activity yet" />
      )}
    </Panel>
  );
}

function Report({ data }: { data: Analytics }) {
  const { performance, overview } = data;
  const rate =
    performance.approval_rate === null ? '—' : `${Math.round(performance.approval_rate * 100)}%`;
  return (
    <div className="stack">
      <div className="stat-row">
        <Stat label="Requests" value={performance.total} note={`${performance.pending} pending`} />
        <Stat
          label="Approval rate"
          value={rate}
          note={`${performance.rejected_by_admin} rejected · ${performance.closed_automatically} closed automatically`}
        />
        <Stat
          label="Average time to decide"
          value={formatHours(performance.average_decision_hours)}
        />
        <Stat
          label="Average time to collect"
          value={formatHours(performance.average_handover_hours)}
          note="After approval"
        />
      </div>

      <Panel title="Activity by week">
        <WeeklyChart weeks={data.weekly} />
      </Panel>

      <div className="columns columns-even">
        <Panel title="Donations by status">
          <BarList
            bars={overview.donations_by_status.map((item) => ({
              key: item.value,
              label: item.label,
              value: item.count,
              color: statusColors[item.value],
            }))}
          />
        </Panel>
        <Panel title="Donations by category">
          <BarList
            bars={data.categories.map((item) => ({
              key: item.category,
              label: item.label,
              value: item.donations,
              detail: `${item.label}: ${item.donations} donations, ${item.requests} requests, ${item.completed_requests} completed`,
            }))}
          />
        </Panel>
      </div>

      <Panel title="Food quantities" flush>
        <div className="table-wrap">
          <table className="table responsive">
            <thead>
              <tr>
                <th scope="col">Unit</th>
                {['Listed', 'Allocated', 'Handed over', 'Available', 'Expired'].map((heading) => (
                  <th key={heading} scope="col" className="align-right">
                    {heading}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {data.unit_totals.map((row) => (
                <tr key={row.unit}>
                  <td className="table-primary">{row.label}</td>
                  {(
                    [
                      ['Listed', row.listed],
                      ['Allocated', row.allocated],
                      ['Handed over', row.delivered],
                      ['Available', row.available],
                      ['Expired', row.expired],
                    ] as const
                  ).map(([label, value]) => (
                    <td key={label} data-label={label} className="align-right num">
                      {formatNumber(value)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>

      <Leaders title="Most active donors" leaders={data.top_donors} noun="Donations" />
      <Leaders title="Most active charities" leaders={data.top_charities} noun="Requests" />
      <p className="muted small">Calculated {formatDateTime(data.generated_at)}.</p>
    </div>
  );
}

function DemoReset() {
  const [open, setOpen] = useState(false);
  const reset = useResetDemo();
  const notify = useToast();
  return (
    <Panel title="Demonstration data">
      <div className="stack">
        <p className="muted small">
          Replace everything with the original fictional records, for example before a presentation.
        </p>
        <div>
          <Button
            variant="danger"
            onClick={() => {
              reset.reset();
              setOpen(true);
            }}
          >
            <ArrowCounterClockwise size={16} aria-hidden="true" />
            Reset demo data
          </Button>
        </div>
      </div>
      {open && (
        <ConfirmDialog
          title="Reset all demo data?"
          confirmLabel="Reset data"
          tone="danger"
          busy={reset.isPending}
          error={reset.error?.message}
          onClose={() => setOpen(false)}
          onConfirm={() =>
            reset.mutate(undefined, {
              onSuccess: (result) => {
                notify(result.message);
                setOpen(false);
              },
            })
          }
        >
          <p>All current users, donations and requests are deleted and recreated.</p>
        </ConfirmDialog>
      )}
    </Panel>
  );
}

export default function ReportsPage() {
  const query = useAnalytics();
  const config = useAppConfig();
  return (
    <>
      <PageHeader
        title="Reports"
        description="Calculated from the records, each time you open this page."
        actions={(['donations', 'requests', 'users'] as const).map((report) => (
          <a
            key={report}
            className="btn btn-secondary btn-sm"
            href={`/api/admin/reports/export/${report}`}
            download
          >
            <DownloadSimple size={15} aria-hidden="true" />
            {report[0]?.toUpperCase()}
            {report.slice(1)} CSV
          </a>
        ))}
      />
      <div className="stack">
        <QueryView query={query} lines={10}>
          {(data) => <Report data={data} />}
        </QueryView>
        {config.data?.demo_mode && <DemoReset />}
      </div>
    </>
  );
}
