// Weekly donations, requests and handovers on one shared axis.
import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent } from 'react';
import type { WeeklyActivity } from '../api/types';
import { formatShortDate } from '../lib/format';
import { niceTicks } from './scale';

const series = [
  { key: 'donations', label: 'Donations listed', color: 'var(--series-1)' },
  { key: 'requests', label: 'Requests made', color: 'var(--series-2)' },
  { key: 'completed', label: 'Handovers completed', color: 'var(--series-3)' },
] as const;

const HEIGHT = 240;
const pad = { top: 12, right: 12, bottom: 28, left: 32 };

function useWidth() {
  const ref = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(640);
  useEffect(() => {
    const element = ref.current;
    if (!element || typeof ResizeObserver === 'undefined') return;
    const observer = new ResizeObserver(([entry]) => {
      if (entry) setWidth(Math.max(240, entry.contentRect.width));
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, []);
  return [ref, width] as const;
}

export function WeeklyChart({ weeks }: { weeks: WeeklyActivity[] }) {
  const [ref, width] = useWidth();
  const [active, setActive] = useState<number | null>(null);

  const ticks = niceTicks(Math.max(0, ...weeks.flatMap((w) => series.map((s) => w[s.key]))));
  const top = ticks[ticks.length - 1] ?? 1;
  const innerWidth = width - pad.left - pad.right;
  const innerHeight = HEIGHT - pad.top - pad.bottom;
  const x = (index: number) =>
    pad.left + (weeks.length > 1 ? (index / (weeks.length - 1)) * innerWidth : innerWidth / 2);
  const y = (value: number) => pad.top + innerHeight - (value / top) * innerHeight;
  const labelEvery = Math.ceil(weeks.length / Math.max(2, Math.floor(innerWidth / 70)));
  const current = active === null ? undefined : weeks[active];

  const onPointer = (event: PointerEvent<SVGSVGElement>) => {
    const offset = event.clientX - event.currentTarget.getBoundingClientRect().left - pad.left;
    const index = Math.round((offset / innerWidth) * (weeks.length - 1));
    setActive(Math.min(weeks.length - 1, Math.max(0, index)));
  };

  const onKey = (event: KeyboardEvent) => {
    const step = event.key === 'ArrowRight' ? 1 : event.key === 'ArrowLeft' ? -1 : 0;
    if (!step) return;
    event.preventDefault();
    setActive((index) =>
      Math.min(weeks.length - 1, Math.max(0, (index ?? weeks.length - 1) + step)),
    );
  };

  return (
    <div>
      <div className="chart-legend">
        {series.map((item) => (
          <span key={item.key}>
            <i className="chart-key" style={{ background: item.color }} aria-hidden="true" />
            {item.label}
          </span>
        ))}
      </div>
      <div className="chart" ref={ref}>
        <svg
          width={width}
          height={HEIGHT}
          viewBox={`0 0 ${width} ${HEIGHT}`}
          role="img"
          aria-label="Weekly activity. Use the arrow keys to read each week, or open the table below."
          tabIndex={0}
          onPointerMove={onPointer}
          onPointerDown={onPointer}
          onPointerLeave={() => setActive(null)}
          onKeyDown={onKey}
          onBlur={() => setActive(null)}
        >
          {ticks.map((tick) => (
            <g key={tick}>
              <line
                className="chart-grid"
                x1={pad.left}
                x2={width - pad.right}
                y1={y(tick)}
                y2={y(tick)}
              />
              <text className="chart-axis" x={pad.left - 8} y={y(tick) + 4} textAnchor="end">
                {tick}
              </text>
            </g>
          ))}
          {weeks.map(
            (week, index) =>
              (weeks.length - 1 - index) % labelEvery === 0 && (
                <text
                  key={week.week_start}
                  className="chart-axis"
                  x={x(index)}
                  y={HEIGHT - 8}
                  textAnchor={index === weeks.length - 1 ? 'end' : 'middle'}
                >
                  {formatShortDate(week.week_start)}
                </text>
              ),
          )}
          {active !== null && (
            <line
              stroke="var(--border-strong)"
              x1={x(active)}
              x2={x(active)}
              y1={pad.top}
              y2={pad.top + innerHeight}
            />
          )}
          {series.map((item) => (
            <g key={item.key}>
              <polyline
                fill="none"
                stroke={item.color}
                strokeWidth={2}
                strokeLinejoin="round"
                strokeLinecap="round"
                points={weeks.map((week, i) => `${x(i)},${y(week[item.key])}`).join(' ')}
              />
              {weeks.map(
                (week, index) =>
                  (index === active || index === weeks.length - 1) && (
                    <circle
                      key={week.week_start}
                      cx={x(index)}
                      cy={y(week[item.key])}
                      r={4}
                      fill={item.color}
                      stroke="var(--surface)"
                      strokeWidth={2}
                    />
                  ),
              )}
            </g>
          ))}
        </svg>
        {current && active !== null && (
          <div
            className="chart-tooltip"
            style={{ left: Math.min(width - 80, Math.max(80, x(active))) }}
            role="status"
          >
            <div>Week of {formatShortDate(current.week_start)}</div>
            {series.map((item) => (
              <div key={item.key}>
                <i className="chart-key" style={{ background: item.color }} aria-hidden="true" />
                {item.label}
                <b>{current[item.key]}</b>
              </div>
            ))}
          </div>
        )}
      </div>
      <details className="data-table">
        <summary>Show as a table</summary>
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th scope="col">Week of</th>
                {series.map((item) => (
                  <th key={item.key} scope="col" className="align-right">
                    {item.label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {weeks.map((week) => (
                <tr key={week.week_start}>
                  <td>{formatShortDate(week.week_start)}</td>
                  {series.map((item) => (
                    <td key={item.key} className="align-right num">
                      {week[item.key]}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </div>
  );
}
