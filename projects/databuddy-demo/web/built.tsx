const CH = `-- What the sorted table and one rollup become in ClickHouse
CREATE TABLE events (
  site_id UInt32, ts DateTime, id String, type LowCardinality(String),
  path String, ref LowCardinality(String), country LowCardinality(String),
  device LowCardinality(String), release LowCardinality(String),
  vid FixedString(16), session_start UInt8, msg String
) ENGINE = MergeTree
PARTITION BY toYYYYMM(ts)
ORDER BY (site_id, ts, id)
TTL ts + INTERVAL 13 MONTH;

CREATE MATERIALIZED VIEW r_country
ENGINE = SummingMergeTree ORDER BY (site_id, hour, type, country) AS
SELECT site_id, toStartOfHour(ts) AS hour, type, country,
       count() AS n, sum(session_start) AS s
FROM events GROUP BY site_id, hour, type, country;`;

const ROWS: [string, string, string][] = [
  ["API server", "Elysia on Bun", "Elysia on Bun. Same framework the posting names; routes, hooks and error handling are real."],
  ["Warehouse", "SQLite table WITHOUT ROWID, sorted by (site, ts, id), four rollup tables", "ClickHouse MergeTree with ORDER BY and SummingMergeTree materialized views. The plan output teaches the same lesson, the numbers do not transfer."],
  ["Metadata", "Drizzle ORM: sites, flags, deploys", "Drizzle on Postgres for relational product data; the analytical path stays in raw SQL."],
  ["Dedupe and rate limit", "In-process map and token bucket", "Redis: SET NX with a TTL for dedupe, a Lua token bucket for limits, so every API instance shares them."],
  ["Write buffer", "In-process queue, flushed every 250 ms or 2,000 rows", "Redis stream or a queue, with a consumer that does large ClickHouse inserts."],
  ["Dashboard", "React single page, hand-drawn SVG charts", "Next.js. The data contracts (series with expected bands, investigation JSON) carry over unchanged."],
];

export function Built() {
  return (
    <div className="stack">
      <section className="card" data-t="arch">
        <div className="card-h"><h2>How the pieces fit</h2></div>
        <svg className="arch" viewBox="0 0 760 190" role="img" aria-label="Architecture: SDK to collect to queue to events and rollups to detector to investigation to Slack and flags">
          {[
            [10, "Tracking SDK", "no cookies"], [140, "POST /collect", "validate, hash, dedupe, limit"], [290, "Queue", "batch 250 ms / 2,000"], [420, "events + 4 rollups", "one transaction"], [570, "Detector", "own-history baseline"],
          ].map(([x, a, b]) => (
            <g key={a as string}><rect x={x as number} y={20} width={120} height={64} rx={8} className="box" /><text x={(x as number) + 60} y={48} textAnchor="middle" className="bt">{a}</text><text x={(x as number) + 60} y={66} textAnchor="middle" className="bs">{b}</text></g>
          ))}
          {[130, 260, 410, 540].map((x) => <path key={x} d={`M${x},52 h10`} className="arrow" />)}
          <g><rect x={570} y={118} width={170} height={56} rx={8} className="box hi" /><text x={655} y={142} textAnchor="middle" className="bt">Investigation</text><text x={655} y={160} textAnchor="middle" className="bs">who, why, what to do</text></g>
          <path d="M630,84 v34" className="arrow" />
          <g><rect x={330} y={118} width={200} height={56} rx={8} className="box" /><text x={430} y={142} textAnchor="middle" className="bt">Slack text + flag change</text><text x={430} y={160} textAnchor="middle" className="bs">simulated, nothing leaves</text></g>
          <path d="M570,146 h-40" className="arrow" />
          <g><rect x={10} y={118} width={290} height={56} rx={8} className="box" /><text x={155} y={142} textAnchor="middle" className="bt">Every route timed by one hook</text><text x={155} y={160} textAnchor="middle" className="bs">p50 / p95 / p99, SLO and error budget</text></g>
        </svg>
      </section>

      <section className="card">
        <div className="card-h"><h2>Demo piece and its production counterpart</h2></div>
        <table className="t" data-t="mapping">
          <thead><tr><th>Part</th><th>In this demo</th><th>In production</th></tr></thead>
          <tbody>{ROWS.map((r) => <tr key={r[0]}><td><b>{r[0]}</b></td><td>{r[1]}</td><td>{r[2]}</td></tr>)}</tbody>
        </table>
        <p className="muted small">Honest label: the warehouse here is SQLite, not ClickHouse. It was chosen so the demo runs in one 640 MB container with no services, and because sort key, range scan and rollup behave the same way in both engines. A ClickHouse server would be the right next step, not a different design.</p>
      </section>

      <section className="card">
        <div className="card-h"><h2>Decisions and trade-offs</h2></div>
        <ul className="plain">
          <li><b>Compare each metric with its own history, per slice.</b> The all-traffic signup rate moved by about a point and a half, less than its normal noise; the iOS Safari slice moved by eleven standard deviations. Alerting on slices that history can explain keeps the alert both early and specific. The price is more series to store, which is why the rollups are keyed by dimension.</li>
          <li><b>Code decides, text is a template.</b> Every number in the alert comes from a query. There is no model in the loop to be wrong about a count; a model could later phrase the message, never compute it.</li>
          <li><b>Session start is a column, not a distinct count.</b> Counting sessions as the sum of a 0/1 flag makes it additive across every rollup. Exact unique visitors across hours would need sketches (ClickHouse uniqState); the demo avoids pretending.</li>
          <li><b>Idempotent by id, bounded by a window.</b> Duplicates are dropped for 10 minutes after first sight. Beyond that, the sort key's primary key rejects an identical (site, ts, id) row. A retry with a different timestamp after 10 minutes would double count; the SDK must reuse the original timestamp, and the API says so.</li>
          <li><b>Reject late data.</b> Events older than 24 hours are refused with a reason. Accepting them would silently change hours that dashboards and alerts already acted on.</li>
          <li><b>Privacy by construction.</b> Raw IP and user agent never reach storage; the only identifier is a hash that rotates daily, so there is nothing to export, consent to or erase for a person.</li>
          <li><b>Small, deletable code.</b> About 1,400 lines of TypeScript for everything on this site; no framework beyond Elysia and React, no state library, no charting library.</li>
        </ul>
      </section>

      <section className="card">
        <div className="card-h"><h2>The same schema in ClickHouse</h2></div>
        <pre className="code" data-t="ddl">{CH}</pre>
      </section>
    </div>
  );
}
