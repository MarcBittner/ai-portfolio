export const percent = (v: number) => `${Math.round(v * 100)}%`;

export function matches(needle: string, ...values: (string | null)[]): boolean {
  const n = needle.trim().toLowerCase();
  return !n || values.some((v) => (v ?? "").toLowerCase().includes(n));
}
