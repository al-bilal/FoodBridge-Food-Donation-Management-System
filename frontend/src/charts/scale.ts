/** A y-axis maximum and ticks that land on whole, round numbers. */
export function niceTicks(max: number, count = 4): number[] {
  const rough = Math.max(1, max) / count;
  const magnitude = 10 ** Math.floor(Math.log10(rough));
  const step = Math.max(
    1,
    [1, 2, 5, 10].map((f) => f * magnitude).find((candidate) => candidate >= rough) ?? 1,
  );
  const top = Math.max(1, Math.ceil(max / step)) * step;
  return Array.from({ length: Math.round(top / step) + 1 }, (_, index) => index * step);
}
