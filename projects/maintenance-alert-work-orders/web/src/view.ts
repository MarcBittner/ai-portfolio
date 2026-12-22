export function line(values: number[], width: number, height: number): string {
  const low = Math.min(...values);
  const span = Math.max(...values) - low || 1;
  return values
    .map((v, i) => `${i ? "L" : "M"}${((i / Math.max(values.length - 1, 1)) * width).toFixed(1)},${(height - ((v - low) / span) * height).toFixed(1)}`)
    .join("");
}

export function changes([vib, temp, amps]: number[]): string[] {
  const signed = (n: number) => `${n > 0 ? "+" : ""}${n || 0}`;
  return [`${signed(Math.round(vib * 100))}%`, `${signed(Math.round(temp))} °C`, `${signed(Math.round(amps * 100))}%`];
}
