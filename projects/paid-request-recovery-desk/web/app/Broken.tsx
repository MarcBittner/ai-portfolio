import { useEffect, useRef, useState } from "react";
import { call, Refused } from "../lib/api";
import type { Break, Choice, Comparison, Item, View } from "../lib/types";
import { dollars, headline, nextDeadline, when } from "../lib/view";
import type { Act } from "./page";

const MODES = {
  silent_after_save: "Saves project 2, then silent",
  silent_before_save: "Silent, project 2 not saved",
  answers: "Answers every call",
};

type Props = { view: View; act: Act; busy: boolean };

export function Broken({ view, act, busy }: Props) {
  const { report, cause, settings, journal } = view;
  const { summary, items } = report;
  const [open, setOpen] = useState<string | null>(null);
  const [mode, setMode] = useState<keyof typeof MODES>("silent_after_save");
  const next = nextDeadline(items);
  const chosen = items.find((i) => i.request_id === open) ?? items[0];
  const detail = useRef<HTMLElement>(null);
  const stoppedAt = journal.findLast((j) => j.state === "unknown");

  const pick = (id: string) => {
    setOpen(id);
    if (matchMedia("(max-width: 900px)").matches) detail.current?.scrollIntoView({ behavior: "smooth" });
  };

  return (
    <>
      <section className="lead">
        <div>
          <h2>{headline(report)}</h2>
          {summary.paid_no_project > 0 && (
            <p>
              {dollars(summary.money_no_project)} taken and no linguist booked.
              {next && <> Next deadline: <b>{next.client}</b>, {next.service} {next.pair}, <b>{when(next.needed_by, settings.as_of)}</b>.</>}
            </p>
          )}
          <p className="small">
            Seven exports compared as of {settings.as_of}: {summary.requests} requests, {summary.healthy} in order, {summary.waiting_for_payment} waiting
            for the client to pay, {summary.broken} broken.
          </p>
        </div>
        <div className="run">
          {stoppedAt ? (
            <>
              <p className="stop" role="status"><b>Stopped.</b> {stoppedAt.text}. Sending it again could book two linguists.</p>
              <button className="main" disabled={busy} onClick={() => act("/api/repair")}>Look it up and continue</button>
            </>
          ) : summary.safe > 0 ? (
            <>
              <button className="main" disabled={busy} onClick={() => act("/api/repair", { project_system: mode })}>
                Run the safe repairs ({summary.safe})
              </button>
              <label>
                Practice: how the project system behaves
                <select value={mode} onChange={(e) => setMode(e.target.value as keyof typeof MODES)}>
                  {Object.entries(MODES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                </select>
              </label>
            </>
          ) : summary.requests > 0 && (
            <p className="fine" role="status">
              <b>No safe repair is left.</b> {summary.for_people ? `${summary.for_people} ${summary.for_people === 1 ? "request waits" : "requests wait"} for a person.` : ""}
            </p>
          )}
        </div>
      </section>

      {summary.requests > 0 && <SharedCause view={view} />}

      <div className="split">
        <section>
          <h3>In the order to handle them</h3>
          <p className="small">A client who can see another client&apos;s papers comes first. Then jobs nobody can deliver, by the date they are needed. Then the rest: money, mail and requests missing from the CRM.</p>
          {items.length === 0 ? <p className="fine">Nothing is broken.</p> : (
            <ol className="queue">
              {items.map((i) => (
                <li key={i.request_id}>
                  <button aria-pressed={i === chosen} onClick={() => pick(i.request_id)}>
                    <span className="who"><b>{i.client}</b> <span className="small id">{i.request_id}</span></span>
                    <span className={i.date_passed ? "due late" : "due"}>{i.date_passed ? "was due " : ""}{when(i.needed_by, settings.as_of)}</span>
                    <span className="what">{i.breaks.map((b) => b.title).join(". ")}</span>
                    <span className={i.breaks.every((b) => b.steps.length) ? "tag safe" : "tag"}>{tag(i.breaks)}</span>
                  </button>
                </li>
              ))}
            </ol>
          )}
          {report.unplaced_payments.map((p) => (
            <p className="stop" key={p.payment_id}>{p.payment_id}, {dollars(p.amount)}: {p.why}.</p>
          ))}
        </section>
        <section ref={detail} className="detail" aria-live="polite">
          {chosen && <Detail key={chosen.request_id} item={chosen} act={act} busy={busy} blocked={!!stoppedAt} />}
        </section>
      </div>

      {journal.length > 0 && <Log view={view} />}
      <Compare view={view} />
    </>
  );
}

function tag(breaks: Break[]): string {
  const people = [...new Set(breaks.filter((b) => !b.steps.length).map((b) => b.owner))];
  const safe = breaks.some((b) => b.steps.length);
  if (breaks.some((b) => b.kind === "no_answer")) return "Look it up first";
  return [safe ? "Safe to repair" : "", people.length ? `${people.join(", ")} must decide` : ""].filter(Boolean).join(" + ");
}

function SharedCause({ view }: { view: View }) {
  const { cause } = view;
  return (
    <section className="cause">
      <h3>What the lost requests share</h3>
      {cause.found ? (
        <>
          <p>
            <b>{cause.broken_inside} of {cause.inside}</b> paid requests were lost where <b>{cause.conditions.join(" and ")}</b>. Among the
            other {cause.outside}: <b>{cause.broken_outside}</b>. The first was paid {cause.first}.
          </p>
          {cause.next.length > 0 && (
            <p>
              Repairing records does not stop this. {cause.next.join(" and ")} {cause.next.length === 1 ? "matches" : "match"} and
              will probably be lost the moment the client pays.
            </p>
          )}
          <details>
            <summary>{cause.conditions.length > 1 ? "Why one field alone is not the answer" : "How other fields compare"}</summary>
            <ul>
              {cause.others.map((o) => (
                <li key={o.conditions[0]}>{o.conditions[0]}: {o.broken_inside} of {o.inside} lost, {o.broken_outside} of {o.outside} outside it.</li>
              ))}
            </ul>
            <p className="small">{cause.why} Requests are counted as lost when the sync itself made no project, also after a repair.</p>
          </details>
        </>
      ) : <p>{cause.why}</p>}
    </section>
  );
}

function Detail({ item, act, busy, blocked }: { item: Item; act: Act; busy: boolean; blocked: boolean }) {
  return (
    <>
      <h3>{item.client}, {item.request_id}</h3>
      <p className="small">{item.service}, {item.pair}, needed by {item.needed_by}</p>
      <ol className="trail">
        {item.trail.map((s) => (
          <li key={s.system} className={s.state}>
            <b>{s.system}</b>
            {s.lines.map((l) => <span key={l}>{l}</span>)}
          </li>
        ))}
      </ol>
      {item.breaks.map((b) => (
        <div className="break" key={b.kind + b.why}>
          <h4>{b.title}</h4>
          <p>{b.why}</p>
          {b.steps.length > 0 && (
            <>
              <p className="small"><b>Safe repair</b>, runs with the button at the top:</p>
              <ol className="steps">{b.steps.map((s) => <li key={s.op}>{s.label}</li>)}</ol>
            </>
          )}
          {b.steps.length === 0 && b.kind !== "no_answer" && <p className="small"><b>{b.owner} must decide.</b>{blocked && b.choices.length > 0 && " Settle the call without an answer first."}</p>}
          <div className="choices">
            {b.choices.map((c) => <Decision key={c.label} choice={c} disabled={busy || blocked} go={(choice) => act("/api/decide", { request_id: item.request_id, choice })} />)}
          </div>
        </div>
      ))}
    </>
  );
}

function Decision({ choice, disabled, go }: { choice: Choice; disabled: boolean; go: (c: Record<string, string>) => void }) {
  const [date, setDate] = useState("");
  if (choice.needs !== "date") return <button disabled={disabled} onClick={() => go(choice)}>{choice.label}</button>;
  return (
    <form onSubmit={(e) => { e.preventDefault(); go({ ...choice, date }); }}>
      <input type="datetime-local" aria-label="New date" required value={date} onChange={(e) => setDate(e.target.value)} />
      <button disabled={disabled}>{choice.label}</button>
    </form>
  );
}

const STATE: Record<string, string> = {
  done: "Done", unknown: "No answer", settled: "No answer", found: "Looked up", absent: "Looked up", decided: "Decided",
};

function Log({ view }: { view: View }) {
  return (
    <section>
      <h3>What was done</h3>
      <div className="scroll">
        <table>
          <thead><tr><th>Request</th><th>Result</th><th>What happened</th></tr></thead>
          <tbody>
            {view.journal.map((j, n) => (
              <tr key={n} className={j.state}><td>{j.request_id}</td><td>{STATE[j.state]}</td><td>{j.text}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function Compare({ view }: { view: View }) {
  const [result, setResult] = useState<Comparison | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { setResult(null); setError(""); }, [view]);
  const run = async () => {
    try {
      setResult(await call<Comparison>("/api/compare", { tables: view.tables, settings: view.settings }));
    } catch (e) {
      setError(e instanceof Refused ? e.message : "The comparison failed.");
    }
  };
  if (!view.report.summary.paid_no_project || view.open_question) return null;
  const line = (name: string, key: "right" | "second_project" | "refused" | "date_passed" | "held") => (
    <tr><td>{name}</td><td>{result!.replay[key] ?? 0}</td><td>{result!.plan[key] ?? 0}</td></tr>
  );
  return (
    <section>
      <h3>Why not just send every payment event again?</h3>
      <p>Both ways run on a copy of the tables above, as if the form were already fixed and the project system answered every call.</p>
      <button onClick={run}>Compare the two ways</button>
      {error && <p className="error">{error}</p>}
      {result && (
        <div className="scroll">
          <table>
            <thead><tr><th>Of {result.requests} lost requests</th><th>Send all again</th><th>Safe repairs</th></tr></thead>
            <tbody>
              {line("One correct project", "right")}
              {line("Second project beside one made by hand", "second_project")}
              {line("Booked for a date that has passed", "date_passed")}
              {line("Refused, language not mapped", "refused")}
              {line("Held for a person", "held")}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
