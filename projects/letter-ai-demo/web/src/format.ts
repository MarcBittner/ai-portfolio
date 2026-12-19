export const money = (k: number) => `$${k.toLocaleString("en-US")}k`;

export function shortDate(iso: string): string {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d)).toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
}

export function kb(bytes: number): string {
  return bytes < 1024 ? `${bytes} B` : `${(bytes / 1024).toFixed(bytes < 10240 ? 1 : 0)} KB`;
}

export function ago(ms: number): string {
  const s = Math.max(0, Math.round(ms / 1000));
  return s < 2 ? "just now" : s < 90 ? `${s} s ago` : `${Math.round(s / 60)} min ago`;
}

export const healthColor = (label: string): "success" | "warning" | "error" => (label === "Healthy" ? "success" : label === "Watch" ? "warning" : "error");

export const AFFILIATION = "Independent portfolio demo built for Letter AI; not affiliated with Letter AI and not their product.";
