import { useEffect, useState } from "react";
import type { ReactNode } from "react";
import { createRoot } from "react-dom/client";

const SID = Math.random().toString(36).slice(2, 12);

async function gql<T>(query: string, variables?: Record<string, unknown>): Promise<T> {
  const r = await fetch("/graphql", {
    method: "POST",
    headers: { "content-type": "application/json", "x-session": SID },
    body: JSON.stringify({ query, variables }),
  });
  const j = await r.json().catch(() => ({ errors: [{ message: `server error ${r.status}` }] }));
  if (j.errors?.length) throw new Error(j.errors[0].message);
  return j.data as T;
}

interface Finding { rule: string; text: string; amount: number }
interface Day { date: string; status: string; billed: number; allowed: number }
interface Line {
  line: string; container: string; charge: string; from: string; to: string; billed: number; allowed: number
  verdict: string; range: number[] | null; calendar: Day[]; findings: Finding[]
}
interface Feeds {
  terminalRows: number; carrierRows: number; repeatsDropped: number; confirmedByBoth: number
  unmapped: { source: string; container: string; code: string }[]
  conflicts: { container: string; event: string; dates: string[] }[]
}
interface Totals { billed: number; dispute: number; review: number; linesOk: number }
interface AuditOut { lines: Line[]; totals: Totals; feeds: Feeds }
interface State {
  invoice: { number: string; carrier: string; issued: string }
  tariff: { charge: string; rate: number; freeDays: number }[]
  notices: { key: string; text: string }[]
  lines: { line: string; container: string; charge: string; from: string; to: string; billed: number }[]
}
interface Reading { proposal: { from: string; to: string } | null; source: string; tier: string; label: string; check: string }
interface Letter { text: string; tier: string; label: string; checksPassed: boolean; check: string }
interface EvalOut {
  cases: number; notices: string; inventedAmountRefused: boolean; passed: boolean
  perRule: { rule: string; expected: number; found: number; correct: number }[]
}
interface LogOut { chainOk: boolean; entries: { n: number; who: string; action: string; detail: string; hash: string }[] }

const AUDIT = `lines { line container charge from to rate billed allowed overcharge atStake verdict range
  calendar { date status billed allowed } findings { rule text amount } }
  totals { billed dispute review linesOk linesDispute linesReview }
  feeds { terminalRows carrierRows repeatsDropped confirmedByBoth unmapped { source container code } conflicts { container event dates } }`;

const usd = (n: number) => `$${Number(n).toLocaleString("en-US")}`;
const verdictClass: Record<string, string> = { ok: "ok", dispute: "bad", review: "warn" };

function Card({ title, hint, error, children }: { title: string; hint?: string; error: string; children: ReactNode }) {
  return (
    <div className="card">
      <h2>{title}</h2>
      {hint && <p className="hint">{hint}</p>}
      {children}
      {error && <div className="note err bad">{error}</div>}
    </div>
  );
}

function Detail({ r }: { r: Line }) {
  return (
    <div className="note">
      <b>{r.line} · {r.container} · {r.charge}</b>
      {r.calendar.length > 0 && r.verdict !== "review" ? (
        <div className="cal">
          {r.calendar.map((d) => (
            <div key={d.date} className={`day ${d.status === "CHARGEABLE" ? "CHARGEABLE" : "bad2"}`}>
              <b>{d.date.slice(5)}</b>
              {d.status.toLowerCase().replace("_", " ")}<br />{usd(d.billed)} billed<br />{usd(d.allowed)} owed
            </div>
          ))}
        </div>
      ) : (
        <p>{r.findings.map((f) => f.text).join("; ")}{r.verdict === "review" ? ". Not disputed automatically." : "."}</p>
      )}
    </div>
  );
}

function App() {
  const [state, setState] = useState<State | null>(null);
  const [res, setRes] = useState<AuditOut | null>(null);
  const [sel, setSel] = useState("L3");
  const [notice, setNotice] = useState("");
  const [who, setWho] = useState("Demo reviewer");
  const [reading, setReading] = useState<Reading | null>(null);
  const [applied, setApplied] = useState<string | null>(null);
  const [letter, setLetter] = useState<Letter | null>(null);
  const [sent, setSent] = useState<string | null>(null);
  const [evalOut, setEvalOut] = useState<EvalOut | null>(null);
  const [logOut, setLogOut] = useState<LogOut | null>(null);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState("");

  useEffect(() => {
    gql<{ state: State }>(`{ state { invoice { number carrier issued } tariff { charge rate freeDays }
      notices { key text } lines { line container charge from to billed } } }`).then((d) => {
      setState(d.state);
      setNotice(d.state.notices[0]?.text ?? "");
    });
  }, []);

  const act = (card: string, id: string, fn: () => Promise<void>) => async () => {
    setBusy(id);
    setErrors((e) => ({ ...e, [card]: "" }));
    try {
      await fn();
    } catch (e) {
      setErrors((x) => ({ ...x, [card]: (e as Error).message }));
    } finally {
      setBusy("");
    }
  };

  const runAudit = act("s1", "run", async () => setRes((await gql<{ runAudit: AuditOut }>(`mutation { runAudit { ${AUDIT} } }`)).runAudit));
  const readNotice = act("s3", "read", async () => {
    setApplied(null);
    setReading((await gql<{ readNotice: Reading }>(
      `mutation($t: String!) { readNotice(text: $t) { proposal { from to } source tier label check } }`, { t: notice })).readNotice);
  });
  const apply = act("s3", "apply", async () => {
    const o = (await gql<{ applyException: { before: number; after: number; audit: AuditOut } }>(
      `mutation($a: String!) { applyException(approver: $a) { before after audit { ${AUDIT} } } }`, { a: who })).applyException;
    setRes(o.audit);
    setSel("L6");
    setReading(null);
    setLetter(null);
    setSent(null);
    setApplied(`Applied. Amount to dispute went from ${usd(o.before)} to ${usd(o.after)}.`);
  });
  const draft = act("s4", "draft", async () => {
    setSent(null);
    setLetter((await gql<{ draftDispute: Letter }>(`mutation { draftDispute { text tier label checksPassed check } }`)).draftDispute);
  });
  const sendNo = act("s4", "sendno", async () => {
    await gql(`mutation { sendDispute(approver: "") { sent } }`);
  });
  const send = act("s4", "send", async () => {
    const o = (await gql<{ sendDispute: { heldForReview: string[] } }>(
      `mutation($a: String!) { sendDispute(approver: $a) { sent simulated heldForReview } }`, { a: who })).sendDispute;
    setSent(`Sent (simulated). Held for review: ${o.heldForReview.join(", ") || "none"}.`);
  });
  const runEval = act("s5", "eval", async () => {
    setLogOut(null);
    setEvalOut((await gql<{ evaluation: EvalOut }>(
      `{ evaluation { cases notices inventedAmountRefused passed perRule { rule expected found correct } } }`)).evaluation);
  });
  const showLog = act("s5", "log", async () => {
    setEvalOut(null);
    setLogOut((await gql<{ log: LogOut }>(`{ log { chainOk entries { n who action detail hash } } }`)).log);
  });

  const selected = res?.lines.find((l) => l.line === sel);
  const t = res?.totals;

  return (
    <>
      <header>
        <b>Freight invoice auditor</b>
        <span>
          Is this demurrage and detention invoice right? Two event feeds that do not quite agree, one carrier invoice, and
          the rule behind every disputed dollar. Code decides every amount; the model only reads notices and words the
          dispute. All data is fictional.
        </span>
        <span className="stack">TypeScript on Node · GraphQL API · React front end · PostgreSQL (embedded) · container deployable to AWS</span>
      </header>
      <main>
        <Card title="1. Audit the invoice" error={errors.s1}
          hint={state ? `Invoice ${state.invoice.number} from ${state.invoice.carrier}, issued ${state.invoice.issued}. Tariff: ${state.tariff.map((x) => `${x.charge} ${usd(x.rate)} a day after ${x.freeDays} free days`).join("; ")}.` : ""}>
          <button id="run" disabled={busy === "run"} onClick={runAudit}>Audit invoice</button>
          {t && res && (
            <div className="big">
              <div>Billed<b>{usd(t.billed)}</b></div>
              <div className="bad">To dispute<b id="tdis">{usd(t.dispute)}</b></div>
              <div className="warn">Needs a person<b>{usd(t.review)}</b></div>
              <div className="ok">Lines correct<b>{t.linesOk} of {res.lines.length}</b></div>
            </div>
          )}
          <div className="scroll">
            {res ? (
              <table>
                <thead><tr><th>Line</th><th>Container</th><th>Charge</th><th>Billed days</th><th>Billed</th><th>Allowed</th><th>Verdict</th><th>Rule that fired</th></tr></thead>
                <tbody>
                  {res.lines.map((r) => (
                    <tr key={r.line} className={`pick ${r.line === sel ? "sel" : ""}`} data-l={r.line} onClick={() => setSel(r.line)}>
                      <td>{r.line}</td><td>{r.container}</td><td>{r.charge}</td>
                      <td>{r.from.slice(5)} to {r.to.slice(5)}</td><td>{usd(r.billed)}</td>
                      <td>{r.verdict === "review" ? `${usd(r.range ? r.range[0] : 0)} or ${usd(r.range ? r.range[1] : r.billed)}` : usd(r.allowed)}</td>
                      <td className={verdictClass[r.verdict]}><b>{r.verdict === "ok" ? "correct" : r.verdict}</b></td>
                      <td>{r.findings.map((f) => <div key={f.rule}><span className="b">{f.rule}</span> {f.text} ({usd(f.amount)})</div>)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              state && (
                <table>
                  <thead><tr><th>Line</th><th>Container</th><th>Charge</th><th>Billed days</th><th>Billed</th></tr></thead>
                  <tbody>
                    {state.lines.map((r) => (
                      <tr key={r.line}><td>{r.line}</td><td>{r.container}</td><td>{r.charge}</td><td>{r.from.slice(5)} to {r.to.slice(5)}</td><td>{usd(r.billed)}</td></tr>
                    ))}
                  </tbody>
                </table>
              )
            )}
          </div>
          {res && <p className="hint">Click a line to see it day by day.</p>}
          {selected && <Detail r={selected} />}
        </Card>

        <Card title="2. What the data feeds sent" error=""
          hint="One feed uses terminal codes and timestamps, the other carrier event names and dates. Repeats are dropped, unknown codes are listed, and a disagreement that changes money goes to a person.">
          {res ? (
            <div id="feeds">
              <div className="big">
                <div>Terminal rows<b>{res.feeds.terminalRows}</b></div>
                <div>Carrier rows<b>{res.feeds.carrierRows}</b></div>
                <div>Confirmed by both<b>{res.feeds.confirmedByBoth}</b></div>
                <div>Repeats dropped<b>{res.feeds.repeatsDropped}</b></div>
              </div>
              {res.feeds.conflicts.map((c) => (
                <div key={c.container + c.event} className="note warn">Feeds disagree: {c.container} {c.event.replace("_", " ")} on {c.dates.join(" vs ")}</div>
              ))}
              {res.feeds.unmapped.map((u) => (
                <div key={u.container + u.code} className="note dim">Unknown {u.source} code "{u.code}" for {u.container}: listed, not guessed.</div>
              ))}
            </div>
          ) : <div className="dim">Run the audit to see what arrived.</div>}
        </Card>

        <Card title="3. A notice arrives as plain text" error={errors.s3}
          hint="The model turns it into a dated exception. Code accepts it only if every date is actually written in the notice. A person applies it, and the invoice is re-audited.">
          <button id="n1" onClick={() => setNotice(state?.notices.find((n) => n.key === "congestion")?.text ?? "")}>Yard-full advisory</button>
          <button id="n2" onClick={() => setNotice(state?.notices.find((n) => n.key === "vague")?.text ?? "")}>Vague advisory</button>
          <textarea id="notice" value={notice} onChange={(e) => setNotice(e.target.value)} />
          <button id="read" disabled={busy === "read"} onClick={readNotice}>Read the notice</button>{" "}
          <input id="who" placeholder="your name" value={who} onChange={(e) => setWho(e.target.value)} />{" "}
          <button id="apply" disabled={!reading?.proposal || busy === "apply"} onClick={apply}>Apply and re-audit</button>
          {reading && (
            <div className="note" id="prop">
              {reading.proposal
                ? <><b className="ok">Proposed:</b> no empty return appointments {reading.proposal.from} to {reading.proposal.to}</>
                : <b className="warn">Nothing to apply.</b>}
              <br /><span className="dim">Check: {reading.check}</span>
              <br /><span className="label">read by {reading.source} · {reading.tier} · {reading.label}</span>
            </div>
          )}
          {applied && <div className="note ok" id="applied">{applied}</div>}
        </Card>

        <Card title="4. Dispute the overcharges" error={errors.s4}
          hint="The model writes the opening. Code rejects any amount or container that the audit did not produce. Nothing is sent without a named person, and lines under review are held back.">
          <button id="draft" disabled={busy === "draft"} onClick={draft}>Draft the dispute</button>{" "}
          <button id="sendno" disabled={!letter?.checksPassed} onClick={sendNo}>Try sending with no approver</button>{" "}
          <button id="send" disabled={!letter?.checksPassed || !!sent} onClick={send}>Approve and send (simulated)</button>
          {letter && (
            <>
              <pre id="letter" style={{ whiteSpace: "pre-wrap" }}>{letter.text}</pre>
              <div className={letter.checksPassed ? "ok" : "bad"}>{letter.check}</div>
              <div className="label">opening: {letter.tier} · {letter.label}</div>
            </>
          )}
          {sent && <div className="note ok" id="sent">{sent}</div>}
        </Card>

        <Card title="5. Does the audit hold up?" error={errors.s5}>
          <button id="eval" disabled={busy === "eval"} onClick={runEval}>Run the eval</button>{" "}
          <button id="log" disabled={busy === "log"} onClick={showLog}>Show the log</button>
          {evalOut && (
            <>
              <div className={`note ${evalOut.passed ? "ok" : "bad"}`} id="gate">
                Regression gate {evalOut.passed ? "PASS" : "FAIL"}: {evalOut.cases} hand-labelled invoice lines, notices {evalOut.notices} on the date rules, invented amount {evalOut.inventedAmountRefused ? "refused" : "accepted"}.
              </div>
              <table>
                <thead><tr><th>Rule</th><th>Expected</th><th>Found</th><th>Correct</th></tr></thead>
                <tbody>{evalOut.perRule.map((p) => <tr key={p.rule}><td>{p.rule}</td><td>{p.expected}</td><td>{p.found}</td><td>{p.correct}</td></tr>)}</tbody>
              </table>
              <p className="dim">A small synthetic set: it catches regressions in the rules, it does not measure accuracy on real invoices.</p>
            </>
          )}
          {logOut && (
            <>
              <div className="note">Hash chain {logOut.chainOk ? "verifies" : "is broken"}.</div>
              <pre>{logOut.entries.map((e) => `${e.n}. ${e.who} · ${e.action} · ${e.detail} · ${e.hash}`).join("\n") || "empty"}</pre>
            </>
          )}
        </Card>
        <p className="dim">GraphQL endpoint: POST /graphql. Every card above is one query or mutation against it.</p>
      </main>
    </>
  );
}

createRoot(document.getElementById("root") as HTMLElement).render(<App />);
