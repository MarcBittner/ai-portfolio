export const pct = (x: number) => `${(x * 100).toFixed(1)}%`;

export const shift = (from: number, to: number) => {
  const points = (to - from) * 100;
  return `${points >= 0 ? "+" : ""}${points.toFixed(1)} points`;
};

export const warning = (maxGap: number) =>
  maxGap > 0.005
    ? `The cap stops the sample from matching the population: one group is still off by ${(maxGap * 100).toFixed(1)} points.`
    : "";
