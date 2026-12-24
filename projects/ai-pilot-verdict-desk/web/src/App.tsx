import { useEffect, useRef, useState } from "react";
import { call, Refused } from "./api";
import { Detail, NumberField } from "./Detail";
import { OwnLog } from "./OwnLog";
import type { Book, Decision, Pilot, Sample } from "./types";
import { ICON, mins, money, moved, whole } from "./view";

export default function App() {
  const [sample, setSample] = useState<Sample | null>(null);
  const [book, setBook] = useState<Book | null>(null);
  const [claims, setClaims] = useState<Record<string, string>>({});
  const [d, setD] = useState<Decision | null>(null);
  const [changes, setChanges] = useState<string[]>([]);
  const [open, setOpen] = useState("");
  const [tab, setTab] = useState<"decide" | "own">("decide");
  const [errors, setErrors] = useState<string[]>([]);
  const [copied, setCopied] = useState("");
  const latest = useRef(0);

  async function decide(next: Book, before: Decision | null) {
    const turn = ++latest.current;
    setBook(next);
    try {
      const got = await call<Decision>("/api/decide", next);
      if (turn !== latest.current) return;
      setErrors([]); setD(got); setChanges([...got.notices, ...moved(before, got)]); setCopied("");
      setOpen((o) => (got.pilots.some((p) => p.name === o) ? o : got.pilots[0].name));
      const kept = next.pilots.map((p) => ({ ...p, left_out: got.pilots.find((r) => r.name === p.name)?.left_out ?? [] }));
      setBook({ ...next, pilots: kept });
    } catch (e) {
      if (turn === latest.current) setErrors((e as Refused).errors);
    }
  }
  async function reset() {
    setTab("decide");
    try {
      const s = await call<Sample>("/api/sample");
      setSample(s); setClaims(s.claims); setOpen("");
      await decide({ log: null, pilots: s.pilots.map((p) => ({ ...p, left_out: [] })), settings: s.settings }, null);
    } catch (e) { setErrors((e as Refused).errors); }
  }
  useEffect(() => { void reset(); }, []);

  const edit = (p: Pilot) => book && decide({ ...book, pilots: book.pilots.map((x) => (x.name === p.name ? p : x)) }, d);
  const show = (name: string) => { setOpen(name); setTimeout(() => document.getElementById("detail")?.scrollIntoView({ behavior: "smooth" })); };
  async function copy() {
    try { await navigator.clipboard.writeText(d!.note); setCopied("Copied."); } catch { setCopied("The browser refused. Select the text and copy it."); }
  }
  const r = d?.pilots.find((p) => p.name === open), pilot = book?.pilots.find((p) => p.name === open);
  const live = d ? d.head.counts.go : 0;

  return (
    <main>
      <header>
        <div><h1>AI pilot verdict desk</h1><p>Which AI pilots in utilization review may go to every reviewer, and which only look good</p></div>
        <button className="quiet" onClick={reset}>Reset sample data</button>
      </header>
      <nav>
        <button className={tab === "decide" ? "tab on" : "tab"} onClick={() => setTab("decide")}>Decisions</button>
        <button className={tab === "own" ? "tab on" : "tab"} onClick={() => setTab("own")}>Your own log</button>
        {book?.log != null && <span className="soft">Showing your log</span>}
      </nav>
      {errors.length > 0 && <div role="alert">{errors.map((e) => <p key={e}>{e}</p>)}</div>}
      {tab === "own" && <OwnLog onUse={(log, pilots) => { setTab("decide"); setClaims({}); setOpen(""); if (book) void decide({ ...book, log, pilots }, null); }} />}
      {tab === "decide" && !d && errors.length === 0 && <p role="status">Reading the case logs…</p>}
      {tab === "decide" && d && book && <>
        <section className="verdict">
          <h2>{d.pilots.length} AI {d.pilots.length === 1 ? "pilot reports" : "pilots report"} {whole(d.head.reported_hours)} hours saved a year. The case logs back {whole(d.head.backed_hours)}.</h2>
          <p>{live === 0 ? "None" : live} of {d.pilots.length} can go to every reviewer. The rest owe you proof, a repair, or the money back.</p>
        </section>
        <div aria-live="polite" className="sticky">{changes.length > 0 && <div className="moved"><strong>What that changed</strong> <button className="link" onClick={() => setChanges([])}>Close</button>
          <ul>{changes.map((c) => <li key={c}>{c}</li>)}</ul></div>}</div>
        <section className="panel">
          <div className="scroll"><table className="main">
            <thead><tr><th>Pilot</th><th>Decision</th><th className="num">Saves per case, reported</th><th className="num">Counted fairly</th><th>Why, and what to do on Monday</th></tr></thead>
            <tbody>{d.pilots.map((p) => (
              <tr key={p.name} className={p.name === open ? "on" : ""}>
                <td><button className="link" aria-pressed={p.name === open} onClick={() => show(p.name)}>{p.name}</button><small>{p.owner}</small></td>
                <td><span className={`badge ${p.verdict}`}>{ICON[p.verdict]} {p.label}</span></td>
                <td className="num" data-label="Reported: ">{mins(p.time.reported)}</td>
                <td className="num" data-label="Counted fairly: ">{mins(p.time.fair)}{p.time.lo !== null && p.time.hi !== null && <small>{p.time.lo.toFixed(1)} to {p.time.hi.toFixed(1)}</small>}</td>
                <td className="why">{p.why.map((w) => <div key={w}>{w}</div>)}<b>{p.action}</b></td>
              </tr>))}</tbody>
          </table></div>
          <div className="row">
            <NumberField label="Extra wrong results you accept, in 100 cases" value={book.settings.limit_points} min={0.5} max={20} step={0.5}
              onChange={(n) => decide({ ...book, settings: { ...book.settings, limit_points: n } }, d)} />
            <NumberField label="Second reads your team can do a week" value={book.settings.reads_per_week} min={1} max={10_000}
              onChange={(n) => decide({ ...book, settings: { ...book.settings, reads_per_week: n } }, d)} />
          </div>
        </section>
        {r && pilot && <Detail r={r} pilot={pilot} book={book} about={book.log === null ? sample?.about[r.name] ?? "" : ""} onPilot={edit}
          claim={claims[r.name] ?? ""} setClaim={(s) => setClaims({ ...claims, [r.name]: s })} />}
        <div className="cols">
          <section className="panel">
            <h2>Where the second reads go</h2>
            <p className="soft">Only pilots that already pay and lack nothing but reads. Most money settled per read comes first.</p>
            {d.reads.length === 0 ? <p>No pilot can be settled by second reads alone right now.</p> :
              <div className="scroll"><table><thead><tr><th>Pilot</th><th className="num">Reads</th><th className="num">At stake a year</th><th className="num">Done in week</th></tr></thead>
                <tbody>{d.reads.map((x) => <tr key={x.pilot}><td>{x.pilot}<small>{x.groups.map((g) => `${g.group}: ${whole(g.reads)}`).join(", ")}</small></td>
                  <td className="num">{whole(x.reads)}</td><td className="num">{money(x.net_year)}<small>{money(x.per_read)} a read</small></td><td className="num">{x.done_week}</td></tr>)}</tbody></table></div>}
          </section>
          <section className="panel">
            <h2>Note to leadership</h2>
            <p className="soft">Written by code from the decisions above.</p>
            <textarea readOnly rows={12} aria-label="Note to leadership" value={d.note} />
            <div className="row"><button onClick={copy}>Copy note</button><span role="status" className="soft">{copied}</span></div>
          </section>
        </div>
      </>}
      <footer>All pilots, reviewers and cases in the sample are invented. An aid for a decision, not a clinical or legal review.</footer>
    </main>
  );
}
