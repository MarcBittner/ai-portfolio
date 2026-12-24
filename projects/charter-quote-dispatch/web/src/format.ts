export const money = (n: number) => `${n < 0 ? "−" : ""}$${Math.abs(n).toLocaleString("en-US")}`;

export const zulu = (iso: string) => {
  const d = new Date(iso);
  const day = d.toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
  return `${day} ${d.toISOString().slice(11, 16)}Z`;
};

// A datetime-local value is read as UTC, the clock a dispatch desk works in.
export const toInput = (iso: string, plusHours: number) =>
  new Date(Date.parse(iso) + plusHours * 3_600_000).toISOString().slice(0, 16);

export const fromInput = (value: string) => `${value}:00Z`;

export const progress = (now: string, departs: string, eta: string) =>
  Math.min(1, Math.max(0, (Date.parse(now) - Date.parse(departs)) / (Date.parse(eta) - Date.parse(departs))));

export const duration = (from: string, to: string) => {
  const minutes = Math.round((Date.parse(to) - Date.parse(from)) / 60_000);
  return `${Math.floor(minutes / 60)}h ${String(minutes % 60).padStart(2, "0")}m`;
};
