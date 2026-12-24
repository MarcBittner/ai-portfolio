import type { Bench, QueryIn, Rung, Spread } from "./api";

export const whole = (n: number) => Math.round(n).toLocaleString("en-US");
export const gb = (n: number) => (n >= 100 ? whole(n) : n >= 10 ? n.toFixed(1) : n >= 0.005 || n === 0 ? n.toFixed(2) : "under 0.01");
export const times = (n: number) => `${n.toFixed(1)}×`;
export const million = (n: number) => (n >= 1e6 ? `${(n / 1e6).toLocaleString("en-US", { maximumFractionDigits: 1 })} M` : whole(n));

/** What the fullest distribution holds and why, in one sentence. */
export function spreadStory(s: Spread, column: string): { hot: boolean; text: string } {
  if (s.hot === null) return { hot: false, text: "Each distribution gets the same share." };
  const all = s.rows.reduce((a, b) => a + b, 0);
  const most = Math.max(...s.rows);
  const share = ((most / all) * 100).toFixed(1);
  if (s.skew < 1.5) return { hot: false, text: `Even enough: the fullest distribution holds ${share}% of the rows. An even share is 1.7%.` };
  const one = (s.value_rows ?? 0) > most / 2;
  return {
    hot: true,
    text: `Distribution ${s.hot + 1} holds ${share}% of the rows, ${times(s.skew)} an even share. ${
      one ? `One value fills it: ${column} = ${s.value}, ${whole(s.value_rows!)} rows.` : "No single value fills it. The column has too few values, or some that are common."}`,
  };
}

/** Where a query of the page stands in the last answer; the page may have gained, lost or edited one since. */
export function askedIndex(asked: QueryIn[], now: QueryIn[], i: number): number {
  const at = asked.indexOf(now[i]);
  return at >= 0 ? at : asked.length === now.length ? i : -1;
}

/** Why a step of the ladder is worth it: the spread it changes and the query it helps most. */
export function reasons(bench: Bench, rung: Rung, queries: QueryIn[]): string[] {
  const today = bench.rungs[0];
  const out = rung.changed.map((t) => {
    const before = bench.tables[t].skew, after = rung.tables[t].skew;
    const spread = Math.abs(before - after) >= 0.3 ? ` The fullest distribution goes from ${times(before)} to ${times(after)} an even share.` : "";
    return `${t}: ${today.designs[t]} becomes ${rung.designs[t]}.${spread}`;
  });
  const gains = rung.queries.map((q) => ({ q, saved: today.queries.find((x) => x.index === q.index)!.week - q.week }));
  const best = gains.reduce((a, b) => (b.saved > a.saved ? b : a));
  if (best.saved > 0) out.push(`It helps most in "${queries[best.q.index].name}": ${gb(best.saved)} GB less each week.`);
  const worse = gains.filter((g) => g.saved < -0.005).sort((a, b) => a.saved - b.saved)[0];
  if (worse) out.push(`It costs more in "${queries[worse.q.index].name}": ${gb(-worse.saved)} GB more each week.`);
  return out;
}
