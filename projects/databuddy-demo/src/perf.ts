import { sqlite } from "./db.ts";
import { DAY, HOUR, SITE_ID } from "./model.ts";
import { clock } from "./state.ts";
import { flushNow } from "./ingest.ts";

const VARIANTS = [
  { id: "scan", name: "Predicate hides the sort key", sql: "SELECT country, COUNT(*) AS n FROM events\nWHERE site = ?1 AND type = 'pageview' AND ts + 0 >= ?2\nGROUP BY country ORDER BY n DESC", note: "ts + 0 stops the engine from using the (site, ts) order, so it reads every row of the site and filters afterwards. This is the shape of a query written without knowing the sort key." },
  { id: "range", name: "Filter on the sort key", sql: "SELECT country, COUNT(*) AS n FROM events\nWHERE site = ?1 AND type = 'pageview' AND ts >= ?2\nGROUP BY country ORDER BY n DESC", note: "Same answer, same table. The range (site, ts) is a contiguous slice of the sorted rows, so only the requested days are read." },
  { id: "rollup", name: "Read the hourly rollup", sql: "SELECT country, SUM(n) AS n FROM r_country\nWHERE site = ?1 AND type = 'pageview' AND hour >= ?2\nGROUP BY country ORDER BY n DESC", note: "A table kept up to date on every insert, one row per (hour, type, country). Dashboard reads touch hundreds of rows instead of hundreds of thousands." },
];

export function perf(days: number) {
  flushNow();
  const since = clock.now - days * DAY;
  const out = VARIANTS.map((v) => {
    const stmt = sqlite.query(v.sql);
    const plan = (sqlite.query("EXPLAIN QUERY PLAN " + v.sql).all(SITE_ID, since) as { detail: string }[]).map((r) => r.detail);
    let answer: unknown = null;
    const times: number[] = [];
    for (let i = 0; i < 7; i++) {
      const t = performance.now();
      answer = stmt.all(SITE_ID, since);
      times.push(performance.now() - t);
    }
    times.sort((a, b) => a - b);
    const rowsRead = v.id === "scan"
      ? (sqlite.query("SELECT COUNT(*) c FROM events WHERE site=?").get(SITE_ID) as { c: number }).c
      : v.id === "range"
        ? (sqlite.query("SELECT COUNT(*) c FROM events WHERE site=? AND ts>=?").get(SITE_ID, since) as { c: number }).c
        : (sqlite.query("SELECT COUNT(*) c FROM r_country WHERE site=? AND hour>=?").get(SITE_ID, since) as { c: number }).c;
    return { id: v.id, name: v.name, sql: v.sql.replace(/\?1/g, "1").replace(/\?2/g, String(since)), note: v.note, plan, rowsRead, ms: +times[3].toFixed(2), answer: answer as { country: string; n: number }[] };
  });
  const same = out.every((o) => JSON.stringify(o.answer) === JSON.stringify(out[0].answer));
  return { days, since, sinceHour: since - (since % HOUR), match: same, variants: out.map(({ answer, ...r }) => ({ ...r, top: answer.slice(0, 3) })), speedup: +(out[0].ms / Math.max(out[2].ms, 0.01)).toFixed(0) };
}
