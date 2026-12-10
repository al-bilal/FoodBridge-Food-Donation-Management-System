import { usePublicImpact } from '../../api/queries';
import { QueryView } from '../../components/Feedback';
import { formatNumber } from '../../lib/format';

/** Headline numbers, computed by the server from real records. */
export function ImpactFigures() {
  const impact = usePublicImpact();
  return (
    <QueryView query={impact} lines={2}>
      {(data) => {
        const figures: [number, string][] = [
          [data.meals_delivered, 'meals handed over'],
          [data.kilograms_delivered, 'kilograms of food handed over'],
          [data.handovers_completed, 'completed handovers'],
          [data.donors + data.charities, `donors and charities in ${data.cities} cities`],
        ];
        return (
          <div className="impact">
            {figures.map(([value, label]) => (
              <p key={label}>
                <strong className="num">{formatNumber(value)}</strong>
                <span>{label}</span>
              </p>
            ))}
          </div>
        );
      }}
    </QueryView>
  );
}
