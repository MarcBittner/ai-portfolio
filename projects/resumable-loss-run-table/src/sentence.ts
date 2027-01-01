export interface Totals {
  pages: number; stops: { after: number; reading: number | null }[]; readAgain: number[]; calledTwice: boolean;
  cents: number; lostCents: number; largeCents: number; seconds: number;
}

const amount = (c: number) => (c < 1 ? `${c.toFixed(2)} cents` : `${c.toFixed(1)} cents`);
const time = (s: number) => (s < 90 ? `${Math.round(s)} seconds` : `${(s / 60).toFixed(1)} minutes`);
const list = (n: number[]) => (n.length < 2 ? `${n[0]}` : `${n.slice(0, -1).join(", ")} and ${n.at(-1)}`);

export function sentence(t: Totals): string {
  const after = [...new Set(t.stops.map((s) => s.after).filter((n) => n > 0))];
  const times = t.stops.length > 1 ? `${t.stops.length} times, ` : "";
  const stopped = !t.stops.length
    ? `Read all ${t.pages} pages in one go`
    : after.length
      ? `Stopped ${times}after page${after.length > 1 ? "s" : ""} ${list(after)} of ${t.pages}, went on from there`
      : `Stopped before the first page was finished, went on from there`;
  const again = !t.stops.length
    ? ""
    : t.readAgain.length
      ? `; ${t.readAgain.length > 1 ? `pages ${list(t.readAgain)} were being read at a stop and were` : `page ${list(t.readAgain)} was being read at a stop and was`} read again (${amount(t.lostCents)} lost, counted)`
      : t.calledTwice ? "; no finished page was read again" : "; no page was read twice";
  const difference = t.largeCents - t.cents;
  const compared = Math.abs(difference) < 0.05
    ? "the same as with the large model everywhere"
    : `${amount(Math.abs(difference))} ${difference > 0 ? "less" : "more"} than with the large model everywhere`;
  return `${stopped}${again}; ${time(t.seconds)} of model time and ${amount(t.cents)}, ${compared}.`;
}
