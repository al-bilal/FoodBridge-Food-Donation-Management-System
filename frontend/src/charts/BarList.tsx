// Horizontal bars with a visible label and value on every row.
import { Fragment } from 'react';

export interface Bar {
  key: string;
  label: string;
  value: number;
  color?: string;
  detail?: string;
}

export function BarList({ bars }: { bars: Bar[] }) {
  const max = Math.max(1, ...bars.map((bar) => bar.value));
  return (
    <div className="bars">
      {bars.map((bar) => (
        <Fragment key={bar.key}>
          <span>{bar.label}</span>
          <div className="bar-track" title={bar.detail ?? `${bar.label}: ${bar.value}`}>
            {bar.value > 0 && (
              <div
                className="bar-fill"
                style={{ width: `${(bar.value / max) * 100}%`, background: bar.color }}
              />
            )}
          </div>
          <span className="num">{bar.value}</span>
        </Fragment>
      ))}
    </div>
  );
}
