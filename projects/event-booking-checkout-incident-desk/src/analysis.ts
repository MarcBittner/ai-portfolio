import type { Analysis, Booking, Candidate, Fix } from "./types";

interface Hypothesis {
  id: string;
  label: string;
  match: (b: Booking) => boolean;
  fix: Fix | null;
}

const rollback: Fix = { id: "rollback", label: "Roll back checkout to release 2.14" };
const reroute: Fix = { id: "reroute", label: "Route new charges to Harbor Pay" };

export const HYPOTHESES: Hypothesis[] = [
  { id: "release-groups", label: "Release 2.15 breaks group bookings (3 or more travellers)", match: (b) => b.release === "2.15" && b.travellers >= 3, fix: rollback },
  { id: "release", label: "Release 2.15 breaks all bookings", match: (b) => b.release === "2.15", fix: rollback },
  { id: "northbank", label: "Northbank Pay is failing", match: (b) => b.provider === "Northbank Pay", fix: reroute },
  { id: "harbor", label: "Harbor Pay is failing", match: (b) => b.provider === "Harbor Pay", fix: null },
  { id: "hotels", label: "Hotel stays are failing", match: (b) => b.kind === "Hotel stay", fix: null },
  { id: "events", label: "Event ticket sales are failing", match: (b) => b.kind === "Event tickets", fix: null },
];

const pct = (n: number, of: number) => (of === 0 ? 0 : Math.round((n / of) * 100));

/**
 * A cause is accepted only if it covers at least 90% of the failures, its bookings fail far more
 * often than the rest, and most of them do fail.
 */
export function score(h: Hypothesis, bookings: Booking[]): Candidate {
  const failed = (b: Booking) => b.status !== "confirmed";
  const inside = bookings.filter(h.match);
  const outside = bookings.filter((b) => !h.match(b));
  const failures = bookings.filter(failed).length;
  const explains = inside.filter(failed).length;
  const failureRatePct = pct(explains, inside.length);
  const restRatePct = pct(outside.filter(failed).length, outside.length);
  const holds = failures > 0 && explains >= failures * 0.9 && failureRatePct >= 90 && restRatePct <= 2;
  return { id: h.id, label: h.label, explains, failures, failureRatePct, restRatePct, holds };
}

export function analyse(bookings: Booking[]): Analysis {
  const candidates = HYPOTHESES.map((h) => score(h, bookings)).sort(
    (a, b) => Number(b.holds) - Number(a.holds) || b.explains - a.explains || b.failureRatePct - a.failureRatePct,
  );
  const cause = candidates.find((c) => c.holds) ?? null;
  return { candidates, cause, fix: HYPOTHESES.find((h) => h.id === cause?.id)?.fix ?? null };
}
