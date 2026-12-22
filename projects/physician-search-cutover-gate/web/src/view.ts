export interface Filters { specialty: string; state: string; availableBy: string; sponsorVisa: boolean }

export function searchQuery(f: Filters): string {
  const q = new URLSearchParams();
  if (f.specialty) q.set("specialty", f.specialty);
  if (f.state) q.set("state", f.state);
  if (f.availableBy) q.set("available_by", f.availableBy);
  if (f.sponsorVisa) q.set("sponsor_visa", "true");
  return q.toString();
}

export const tone = (status: string): string =>
  status === "Blocked" ? "bad" : status === "Needs sign-off" ? "warn" : "good";
