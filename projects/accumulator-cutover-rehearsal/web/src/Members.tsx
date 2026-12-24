import { useEffect, useRef, useState } from "react";
import { post } from "./api";
import type { Report, Trace } from "./types";
import { folded, num, pair, partings, some, toCsv, usd } from "./view";

const WHY: Record<string, string> = {
  gap: "a claim is missing", opening: "copied balance", double: "a claim counted twice", stale: "a correction ignored", unfinished: "copy not complete",
  stopped: "old service not written", resent: "file counted twice", year: "last year's claim", limit: "cut at the limit" };

export function Members({ r, claims }: { r: Report; claims: string | null }) {
  const [view, setView] = useState<"wrong" | "changes">(r.verdict.kind === "go" ? "changes" : "wrong");
  const [trace, setTrace] = useState<Trace | null>(null);
  const [error, setError] = useState("");
  const [many, setMany] = useState(25);
  const [copied, setCopied] = useState("");
  const panel = useRef<HTMLDivElement>(null);
  const asked = useRef(0);
  const look = async (member: string, jump = true) => {
    const mine = ++asked.current;
    setError("");
    try {
      const t = await post<Trace>("/api/member", { member, plan: r.plan, claims });
      if (mine !== asked.current) return;
      setTrace(t);
      if (jump) requestAnimationFrame(() => panel.current?.scrollIntoView({ block: "start", behavior: "smooth" }));
    } catch (e) { if (mine === asked.current) { setError((e as Error).message); setTrace(null); } }
  };
  const open = trace?.member;
  useEffect(() => { if (open) void look(open, false); }, [r]);
  const copy = async () => {
    try { await navigator.clipboard.writeText(toCsv(r.changes)); setCopied("Copied"); } catch { setCopied("The browser did not allow it."); }
    setTimeout(() => setCopied(""), 4000);
  };
  const button = (m: string) => <button className="link" onClick={() => look(m)}>{m}</button>;

  return (
    <section>
      <div className="row" role="group" aria-label="Show">
        <button className="quiet" aria-pressed={view === "wrong"} onClick={() => setView("wrong")}>Got a wrong answer ({num(r.people_total)})</button>
        <button className="quiet" aria-pressed={view === "changes"} onClick={() => setView("changes")}>Answer changes when everyone moves ({num(r.changes_total)})</button>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      <div ref={panel} className="panel">{trace && <TraceView t={trace} close={() => setTrace(null)} />}</div>
      <p className="hint">Amounts are what is left: deductible / out-of-pocket. Press a member to see each claim.</p>
      {view === "wrong" ? (r.people.length ? (
        <div className="scroll cards"><table>
          <thead><tr><th>Member</th><th className="n">Wrong answers</th><th>From</th><th>Main reason</th><th className="n">Largest error: said</th><th className="n">Right</th></tr></thead>
          <tbody>{r.people.slice(0, many).map((p) => (
            <tr key={p.member}><td>{button(p.member)}</td><td className="n" data-label="Wrong answers">{p.answers}</td><td data-label="From">{p.by} service</td><td data-label="Reason">{WHY[p.cause]}</td><td className="n" data-label="Said">{pair(p.said)}</td><td className="n" data-label="Right">{pair(p.right)}</td></tr>))}</tbody>
        </table></div>) : <p>None.</p>) : (r.changes.length ? <>
        <p>These members see another balance on the day everyone moves. <button className="quiet" onClick={copy}>Copy the list as CSV</button> <span role="status">{copied}</span></p>
        <div className="scroll cards"><table>
          <thead><tr><th>Member</th><th className="n">Old service says</th><th className="n">New service says</th><th>Which is right</th></tr></thead>
          <tbody>{r.changes.slice(0, many).map((c) => {
            const is = (x: number[]) => x[0] === c.right[0] && x[1] === c.right[1];
            return <tr key={c.member} className={is(c.new) ? "" : "bad"}><td>{button(c.member)}</td><td className="n" data-label="Old says">{pair(c.old)}</td><td className="n" data-label="New says">{pair(c.new)}</td>
              <td data-label="Right is">{is(c.new) ? "new" : is(c.old) ? "old" : `neither, it is ${pair(c.right)}`}</td></tr>;
          })}</tbody>
        </table></div></> : <p>No answer changes on that day.</p>)}
      {(view === "wrong" ? r.people : r.changes).length > many && <p><button className="quiet" onClick={() => setMany(many + 100)}>Show more</button></p>}
    </section>
  );
}

function TraceView({ t, close }: { t: Trace; close: () => void }) {
  const [all, setAll] = useState(false);
  const part = partings(t.lines, t.begin);
  const same = (a: number[], b: number[]) => a[0] === b[0] && a[1] === b[1];
  const lines = folded(all ? t.lines : t.lines.filter((l, i) => l.kind !== "lookup" || l.wrong || i === part.old));
  const both = (x: number[]) => `${usd(x[0])}, ${usd(x[1])}`;
  const kind = (l: (typeof lines)[number]) => l.kind === "lookup" ? (l.times > 1 ? `Clinics ask ${l.times} times` : "A clinic asks") : l.version > 1 ? (l.ded || l.oop ? `Correction ${l.claim} v${l.version}` : `Taken back ${l.claim}`)
    : `${l.kind === "pharmacy" ? "Pharmacy" : "Claim"} ${l.claim}`;
  return (
    <article>
      <div className="top"><h2>Member {t.member}</h2><button className="quiet" onClick={close}>Close</button></div>
      <p>On 2 November the old row of this family was <code>{t.begin.row || "empty"}</code>. That is person, deductible and out-of-pocket paid, in cents.
        {same(t.begin.old, t.begin.right) ? " It was right for this member." : " It was already wrong for this member."}</p>
      {t.ledger.length > 0 && <>
        <p><b>Claims of this family that the new service has wrong at the end:</b></p>
        <ul>{t.ledger.map((x) => (
          <li key={x.claim}>{x.claim}{x.version > 1 && `, version ${x.version}`} for {x.member}, {x.when || "before 2 November"}: paid {both(x.right)}. The new service has {x.has ? both(x.has) : "nothing"}.</li>))}</ul></>}
      <div className="scroll cards"><table>
        <thead><tr><th>When</th><th>What</th><th>For</th><th className="n">Paid</th><th className="n">Old says left</th><th className="n">New says left</th><th className="n">Right</th></tr></thead>
        <tbody>
          <tr><td>Before</td><td>Since January</td><td /><td /><td data-label="Old says left" className={`n ${same(t.begin.old, t.begin.right) ? "" : "off"}`}>{pair(t.begin.old)}</td><td className="n" data-label="New says left">-</td><td className="n" data-label="Right">{pair(t.begin.right)}</td></tr>
          {lines.map((l, i) => (
            <tr key={i} className={l.wrong ? "bad" : ""}>
              <td>{l.when}{l.times > 1 && ` to ${l.until}`}</td><td>{kind(l)}{l.year && l.year !== 2026 ? ` (service in ${l.year})` : ""}{l.wrong ? <b>, {l.wrong} is wrong</b> : ""}</td><td className="nowrap" data-label="For">{l.member}</td>
              <td className="n" data-label="Paid">{l.kind === "lookup" ? "" : both([l.ded, l.oop])}</td>
              <td data-label="Old says left" className={`n ${same(l.old, l.right) ? "" : "off"}`}>{pair(l.old)}</td><td data-label="New says left" className={`n ${same(l.new, l.right) ? "" : "off"}`}>{pair(l.new)}</td><td className="n" data-label="Right">{pair(l.right)}</td>
            </tr>))}
        </tbody>
      </table></div>
      <p className="hint">Paid and left are each deductible, then out-of-pocket. Red amounts differ from the claims. Before the copy is complete the new service is expected to be off. <button className="quiet" onClick={() => setAll(!all)}>{all ? "Hide right answers" : "Show right answers too"}</button>
        {t.total > t.lines.length && ` The first ${t.lines.length} of ${some(t.total, "line")}.`}</p>
    </article>
  );
}
