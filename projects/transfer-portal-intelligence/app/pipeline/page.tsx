import { COVERAGE_FIELDS, FEED_CADENCE, FEED_LABEL, type Feed } from "@/lib/pipeline";
import { coverage, feedSummary, providerCompare, recentRejects, rejectReasons, runs } from "@/lib/pipelineq";
import { dayDate } from "@/lib/domain";
import { view } from "@/lib/view";

const LATE: Record<Feed, number> = { portal: 2, roster: 2, juco: 3, hs: 8 };
const runLabel = (d: number) => (d === 0 ? "initial load" : dayDate(d));

export default async function Page() {
  const { vid, day } = await view();
  const [sum, rs, reasons, rej, cov, prov] = await Promise.all([feedSummary(day), runs(day), rejectReasons(day), recentRejects(day), coverage(day), providerCompare(vid, day)]);
  return (
    <>
      <h1>Data pipeline</h1>
      <p className="lead">Four synthetic feeds arrive on their own schedules. Every row is checked; bad rows are rejected with a reason and counted, and never reach a profile. Advance the day to run the next feeds.</p>
      <div className="card scroll">
        <h3>Feeds and freshness (day {day})</h3>
        <table><thead><tr><th>Feed</th><th>Cadence</th><th>Last run</th><th>Freshness</th><th>Rows in last run</th><th>Accepted</th><th>Rejected</th></tr></thead><tbody>
          {sum.map((s) => (
            <tr key={s.feed}><td>{FEED_LABEL[s.feed]}</td><td>{FEED_CADENCE[s.feed]}</td><td>{s.last_run === null ? "never" : runLabel(s.last_run)}</td>
              <td>{s.lag === null ? "no data" : s.lag > LATE[s.feed] ? <span className="conf">Late by {s.lag - LATE[s.feed]} day{s.lag - LATE[s.feed] === 1 ? "" : "s"}</span> : s.lag === 0 ? "Fresh today" : `${s.lag} day${s.lag === 1 ? "" : "s"} old, on schedule`}</td>
              <td>{s.last_rows}</td><td>{s.accepted}</td><td>{s.rejected}</td></tr>
          ))}
        </tbody></table>
      </div>
      <div className="two">
        <div className="card scroll">
          <h3>Run history (latest)</h3>
          <table><thead><tr><th>Run</th><th>Feed</th><th>Rows</th><th>Accepted</th><th>Rejected</th></tr></thead><tbody>
            {rs.map((r) => <tr key={r.feed + r.run_day}><td>{runLabel(r.run_day)}</td><td>{FEED_LABEL[r.feed as Feed]}</td><td>{r.rows_in}</td><td>{r.accepted}</td><td>{r.rejected}</td></tr>)}
          </tbody></table>
        </div>
        <div className="card scroll">
          <h3>Why rows were rejected</h3>
          <table><thead><tr><th>Reason</th><th>Rows</th></tr></thead><tbody>{reasons.map((r) => <tr key={r.reason}><td>{r.reason}</td><td>{r.n}</td></tr>)}</tbody></table>
          <h3>Latest rejected rows</h3>
          <table><thead><tr><th>Feed</th><th>Row</th><th>Name</th><th>Reason</th></tr></thead><tbody>{rej.map((r) => <tr key={r.feed + r.row_id}><td>{r.feed}</td><td>{r.row_id}</td><td>{r.name || "blank"}</td><td>{r.reason}</td></tr>)}</tbody></table>
        </div>
      </div>
      <div className="card scroll">
        <h3>Coverage: share of accepted rows that fill each field</h3>
        <table><thead><tr><th>Feed</th><th>Rows</th>{COVERAGE_FIELDS.map((f) => <th key={f}>{f.replace("_", " ")}</th>)}</tr></thead><tbody>
          {cov.map((c) => <tr key={c.feed}><td>{FEED_LABEL[c.feed as Feed]}</td><td>{c.rows}</td>{COVERAGE_FIELDS.map((f) => <td key={f}>{c.pct[f]}%</td>)}</tr>)}
        </tbody></table>
      </div>
      <div className="card scroll">
        <h3>Trial of a new data provider, side by side</h3>
        <p className="muted">The provider&apos;s file is matched to our athletes by name and sport. “Adds” are athletes we do not have today; “disagrees” are fields where both sides have a value and the values differ.</p>
        <div className="stats">
          <div className="stat"><b>{prov.total}</b>provider rows</div>
          <div className="stat"><b>{prov.matched}</b>match an athlete we have</div>
          <div className="stat"><b>{prov.adds}</b>adds: athletes we do not have</div>
          <div className="stat"><b>{prov.fills_agent}</b>agent values we are missing</div>
          <div className="stat"><b>{prov.dis_height}</b>disagree on height</div>
          <div className="stat"><b>{prov.dis_position}</b>disagree on position</div>
          <div className="stat"><b>{prov.dis_agent}</b>disagree on agent</div>
        </div>
        <table><thead><tr><th>Athlete</th><th>Sport</th><th>Field</th><th>Ours</th><th>Provider</th></tr></thead><tbody>
          {prov.samples.map((s, i) => <tr key={i}><td>{s.name}</td><td>{s.sport}</td><td>{s.field}</td><td>{s.field === "height" ? `${Math.floor(Number(s.ours) / 12)}'${Number(s.ours) % 12}"` : s.ours}</td><td>{s.field === "height" ? `${Math.floor(Number(s.theirs) / 12)}'${Number(s.theirs) % 12}"` : s.theirs}</td></tr>)}
        </tbody></table>
      </div>
    </>
  );
}
