// Finds bursts of movement in a film: one mean frame difference per sample, fps samples a second.
export function findReps(energy, fps, { minSpread = 0.15, mergeGap = 0.8, minLength = 0.3 } = {}) {
  if (energy.length < 3) return [];
  const sorted = [...energy].sort((a, b) => a - b);
  const at = (q) => sorted[Math.floor(q * (sorted.length - 1))];
  const floor = at(0.2);
  const spread = at(0.95) - floor;
  if (spread < minSpread) return [];
  const threshold = floor + 0.3 * spread;
  const runs = [];
  energy.forEach((e, i) => {
    if (e <= threshold) return;
    const run = runs.at(-1);
    if (run && (i - run.end) / fps <= mergeGap) run.end = i;
    else runs.push({ start: i, end: i });
  });
  return runs
    .filter((r) => (r.end - r.start + 1) / fps >= minLength)
    .map(({ start, end }) => {
      let weight = 0;
      let sum = 0;
      for (let i = start; i <= end; i++) {
        const w = Math.max(0, energy[i] - threshold);
        weight += w;
        sum += w * i;
      }
      return Math.round((sum / weight / fps) * 10) / 10;
    });
}

export function frameDifference(a, b) {
  let total = 0;
  for (let i = 0; i < a.length; i += 4) {
    total += Math.abs(a[i] - b[i]) + Math.abs(a[i + 1] - b[i + 1]) + Math.abs(a[i + 2] - b[i + 2]);
  }
  return total / ((a.length / 4) * 3);
}
