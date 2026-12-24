import { useDeferredValue, useEffect, useMemo, useState, type MouseEvent } from "react";
import { Pile } from "./Badges";
import { markPrinted } from "./engine/plan";
import { FILE_LABEL, toText } from "./engine/read";
import type { Accounts, FileKind, Plan, Rules } from "./engine/types";
import { runSheets, saveWorkbook } from "./excel";
import { Files } from "./Files";
import { Questions } from "./Questions";
import { EXPORTS } from "./sample";
import { compute, fresh, keep, leftOver, restore, type Result, type SourceFile, type Work } from "./state";

type Tab = "ask" | "new" | "reprint" | "pull" | "leave";
const TABS: [Tab, string, string][] = [
  ["ask", "Ask first", "questions"],
  ["new", "Print", "no badge yet"],
  ["reprint", "Reprint", "badge is wrong"],
  ["pull", "Pull", "take off the table"],
  ["leave", "Leave", "right as printed"],
];
const many = (n: number, one: string, more: string) => `${n} ${n === 1 ? one : more}`;

export function App() {
  const [work, setWork] = useState<Work>(restore);
  const [tab, setTab] = useState<Tab>("ask");
  const [note, setNote] = useState("");
  const [previous, setPrevious] = useState<SourceFile | null>(null);
  const settled = useDeferredValue(work);
  const result = useMemo(() => compute(settled), [settled]);
  useEffect(() => keep(work), [work]);

  const plan = result.plan;
  const change = (kind: FileKind, f: SourceFile) => {
    setNote("");
    if (kind === "registration" && plan && !plan.incomplete) setPrevious(work.files.registration);
    setWork((w) => ({ ...w, files: { ...w.files, [kind]: f } }));
  };
  const answer = (id: string, value: string | null) =>
    setWork((w) => {
      const { [id]: _, ...rest } = w.answers;
      return { ...w, answers: value === null ? rest : { ...rest, [id]: value } };
    });
  const reset = () => {
    setWork(fresh());
    setPrevious(null);
    setTab("ask");
    setNote("The sample event is back as it was.");
  };
  const left = leftOver(work);
  const lastGood = previous ?? (left.length ? null : fresh().files.registration);
  // Buttons change places after a press. The second half of a double click must not press the one that moved there.
  const once = (e: MouseEvent) => {
    if (e.detail > 1 && (e.target as Element).closest("button")) e.stopPropagation();
  };
  return (
    <div onClickCapture={once}>
      <header>
        <span className="brand">Badge run check</span>
        <button className="quiet" onClick={reset}>Reset sample data</button>
      </header>
      <main>
        <Headline result={result} />
        <p className="intro">
          For the registration desk. Guests kept registering, cancelling and changing details after the badges went to print. This page compares the export,
          the client's list and the print file, and says which badges to print, reprint and pull. The sample event is invented.
        </p>
        {plan && !plan.incomplete && plan.questions.length > 0 && (
          <p className="start"><b>Start here:</b> answer the {many(plan.questions.length, "question", "questions")} below, then press <b>Download the run for Excel</b>.</p>
        )}
        <p className="using"><b>{work.files.registration.name}</b> against <b>{work.files.printed.name}</b>. <a href="#files">Use your own files</a></p>
        <p className="note" role="status">{note}</p>
        {left.length > 0 && (
          <p className="alert">Your own file is now compared with sample data. <b>{left.map((k) => FILE_LABEL[k]).join(" and ")}</b> still {left.length === 1 ? "holds" : "hold"} the sample. <a href="#files">Go to the files</a></p>
        )}
        {result.problems.length > 0 && <Problems result={result} />}
        {plan?.incomplete && <Incomplete plan={plan} goOn={() => answer(`complete:${result.reads.registration.rows.length}`, "yes")} lastGood={lastGood} back={() => lastGood && change("registration", lastGood)} />}
        {plan && !plan.incomplete && (
          <div className="desk">
            <section className="piles">
              <nav aria-label="Piles">
                {TABS.map(([id, label, hint]) => (
                  <button key={id} aria-pressed={tab === id} data-pile={id} onClick={() => setTab(id)}>
                    <b>{id === "ask" ? plan.questions.length : plan.counts[id]}</b><span>{label}</span><small>{hint}</small>
                  </button>
                ))}
              </nav>
              <div className="body">
                {tab === "ask" ? <Questions result={result} work={settled} answer={answer} /> : <Pile plan={plan} action={tab} />}
              </div>
            </section>
            <aside>
              <Run {...{ plan, work, setWork, setNote, setTab, change }} />
              <Lookup result={result} />
              <RowCheck a={plan.accounts} headcount={plan.headcount} rows={result.reads.registration.rows.length + result.reads.registration.unreadable.length} badges={result.reads.printed.rows.length + result.reads.printed.unreadable.length} />
            </aside>
          </div>
        )}
        <HouseRules rules={work.rules} set={(rules) => setWork((w) => ({ ...w, rules }))} />
        <Files work={work} result={result} change={change} />
      </main>
    </div>
  );
}

function Headline({ result }: { result: Result }) {
  const { plan, reads } = result;
  if (!plan) return <h1>One of the files cannot be read yet.</h1>;
  if (plan.incomplete) return <h1>Stop. This export does not look complete.</h1>;
  const c = plan.counts, wrong = c.reprint + c.pull, badges = reads.printed.rows.length;
  if (!badges) return <h1>First run: {many(c.new, "badge", "badges")} to print{plan.questions.length ? `, ${many(plan.questions.length, "question", "questions")} first` : ""}.</h1>;
  if (!wrong && !c.new && !plan.questions.length) return <h1>The badges on the table match the list.</h1>;
  return (
    <h1>
      {many(badges, "badge is", "badges are")} printed. {wrong ? `${wrong} ${wrong === 1 ? "is" : "are"} now wrong` : "None is wrong"}, {c.new ? `${many(c.new, "guest has", "guests have")} none` : "no guest is without one"}
      {plan.questions.length ? `, and ${many(plan.questions.length, "question", "questions")} must be answered first` : ""}.
    </h1>
  );
}

function Problems({ result }: { result: Result }) {
  return (
    <div className="alert big" role="alert">
      {result.problems.map((p) => <p key={p.kind}><b>{FILE_LABEL[p.kind]}:</b> {p.text}</p>)}
      <p><a href="#files">Go to the files</a></p>
    </div>
  );
}

function Incomplete({ plan, goOn, back, lastGood }: { plan: Plan; lastGood: SourceFile | null; goOn: () => void; back: () => void }) {
  const { missing, printed, examples } = plan.incomplete!;
  return (
    <div className="alert big" role="alert">
      <p><b>{missing} of the {printed} printed badges have no row in this export</b>, not even a cancelled one: {examples.join(", ")}{missing > examples.length ? " and others" : ""}.</p>
      <p>A report with a filter left on looks like this. No badge is pulled. Run the report again with every status and every date.</p>
      <div className="row">{lastGood && <button className="primary" onClick={back}>Go back to: {lastGood.name}</button>}<button onClick={goOn}>It is complete, go on</button></div>
    </div>
  );
}

interface RunProps {
  plan: Plan;
  work: Work;
  setWork: (f: (w: Work) => Work) => void;
  setNote: (s: string) => void;
  setTab: (t: Tab) => void;
  change: (kind: FileKind, f: SourceFile) => void;
}

function Run({ plan, work, setWork, setNote, setTab, change }: RunProps) {
  const [busy, setBusy] = useState(false);
  const c = plan.counts, open = plan.questions.length, todo = c.new + c.reprint + c.pull;
  const save = async () => {
    setBusy(true);
    try {
      await saveWorkbook("badge-run.xlsx", runSheets(plan));
      setNote("badge-run.xlsx is saved, with sheets for the printer, the desk and the row check.");
    } catch {
      setNote("The workbook could not be saved in this browser.");
    }
    setBusy(false);
  };
  const done = () => {
    setWork((w) => {
      const { before: _, ...now } = w;
      return { ...now, before: now, files: { ...w.files, printed: { name: "Badges after this run", text: toText(markPrinted(plan)), mapping: {} } } };
    });
    setNote("Marked as printed. The next export is compared with the badges now on the table.");
  };
  return (
    <section className="run">
      <h2>This print run</h2>
      <p className="sum"><b>{c.new + c.reprint}</b> to the printer, <b>{c.reprint + c.pull}</b> off the table</p>
      {open > 0 && <p className="held">{many(open, "question is", "questions are")} open. Those guests are held back from the run. <button className="link" onClick={() => setTab("ask")}>Show them</button></p>}
      {todo > 0 ? (
        <>
          <button className={open ? "" : "primary"} disabled={busy} onClick={save}>Download the run for Excel</button>
          <button onClick={done}>Mark this run as printed</button>
        </>
      ) : (
        <p>Nothing to print or pull.</p>
      )}
      {work.before && (
        <>
          {work.files.registration.text === EXPORTS.monday.text && <button className={todo ? "" : "primary"} onClick={() => { change("registration", { name: EXPORTS.tuesday.label, text: EXPORTS.tuesday.text, mapping: {} }); setNote("Tuesday 06:30 export loaded, and compared with the badges now on the table."); }}>Load the Tuesday 06:30 export</button>}
          <button className="link" onClick={() => { setWork((w) => (w.before ? { ...w.before, before: null } : w)); setNote("The print run is taken back."); }}>Undo the print run</button>
        </>
      )}
    </section>
  );
}

function Lookup({ result }: { result: Result }) {
  const { lookup, lookupByNumber: number, reads, plan } = result;
  if (!reads.printed.rows.some((b) => b.email)) return null;
  return (
    <section className="lookup">
      <h2>The same job with VLOOKUP on email</h2>
      {lookup.length ? (
        <>
          <p>A lookup between the export and the print file gets {many(lookup.length, "guest", "guests")} wrong{plan!.questions.length > 0 && ", not counting the open questions"}:</p>
          <ul>{lookup.slice(0, 8).map((l) => <li key={l.name + l.what}><b>{l.name}</b><span>{l.what}</span></li>)}</ul>
          {lookup.length > 8 && <p>and {lookup.length - 8} more.</p>}
          <p className="why">Assistants book several guests under one email, and guests register again under a private one.</p>
          {reads.printed.rows.some((b) => b.conf) && (
            <p className="why">
              {number.length ? `A lookup on the confirmation number gets ${number.length} wrong: ${number.slice(0, 3).map((l) => `${l.name}, ${l.what}`).join("; ")}${number.length > 3 ? "; and others" : ""}. A second registration has a second number.`
                : "A lookup on the confirmation number gets these right."}
            </p>
          )}
        </>
      ) : <p>On these files a plain lookup would give the same badges.</p>}
    </section>
  );
}

function RowCheck({ a, headcount, rows, badges }: { a: Accounts; headcount: number; rows: number; badges: number }) {
  const r = a.registration, t = a.printed;
  const lines = (xs: [string, number][]) => xs.filter(([, n]) => n > 0).map(([k, n]) => <tr key={k}><td>{k}</td><td>{n}</td></tr>);
  return (
    <section className="check">
      <h2>Every row is accounted for</h2>
      <table>
        <tbody>
          <tr><th colSpan={2}>Registration export</th></tr>
          {lines([["One badge each", r.badge], ["Second row of the same person", r.merged], ["Cancelled or not coming", r.cancelled], ["Waitlisted", r.waitlisted], ["Waiting for an answer", r.ask], ["No name, not read", r.unreadable]])}
          <tr className="total"><td>Rows in the export</td><td>{rows}</td></tr>
          <tr><th colSpan={2}>Print file</th></tr>
          {lines([["Right as printed", t.leave], ["Replaced by a reprint", t.reprint], ["Pulled", t.pull], ["Waiting for an answer ", t.ask], ["No name, not read ", t.unreadable]])}
          <tr className="total"><td>Badges printed so far</td><td>{badges}</td></tr>
        </tbody>
      </table>
      <p>Badges on the table after this run: <b>{headcount}</b>{r.ask > 0 && ", plus the open ones"}</p>
    </section>
  );
}

function HouseRules({ rules, set }: { rules: Rules; set: (r: Rules) => void }) {
  return (
    <section className="rules">
      <h2>House rules</h2>
      <label>When only the job title changed, reprint
        <select value={rules.titleReprint} onChange={(e) => set({ ...rules, titleReprint: e.target.value as Rules["titleReprint"] })}>
          <option value="client">for people on the client's list</option>
          <option value="all">for everybody</option>
          <option value="none">for nobody</option>
        </select>
      </label>
      <label>For people on the client's list, take the job title from
        <select value={rules.titleFrom} onChange={(e) => set({ ...rules, titleFrom: e.target.value as Rules["titleFrom"] })}>
          <option value="client">the client's list</option>
          <option value="registration">the registration</option>
        </select>
      </label>
      <p>Fixed: a changed name, company or badge type is a reprint. "LLC" and "Inc." do not count as a change. The badge type comes from the client's list when the guest is on it.</p>
    </section>
  );
}
