import { type ReactNode, useCallback, useEffect, useRef, useState } from "react";
import { longDate, shortDate } from "../src/format.js";
import type { Note } from "../src/note.js";
import type { Claim } from "../src/review.js";
import type { Detail, Row } from "../src/server.js";
import type { Item, Plan, Status, Verdict } from "../src/types.js";
import { checkLabel, slipLabel } from "./labels.js";
import { type View, planOf, readView, writeView } from "./plans.js";

const VERDICT: Record<Verdict, string> = { on_track: "On track", at_risk: "At risk", miss: "Likely to miss" };
const STATUS: Record<Status, string> = { green: "Green", yellow: "Yellow", red: "Red" };
const CLAIM: Record<Claim["state"], [string, string]> = {
  holds: ["good", "Holds"], fails: ["bad", "Does not hold"], left_out: ["warn", "Left out of the report"], clear: ["plain", "Nothing to flag"],
};
const KIND: Record<Item["kind"], string> = { core: "Core", compliance: "Legal requirement", optional: "Optional" };
const TONE: Record<Status | Verdict, string> = { green: "good", yellow: "warn", red: "bad", on_track: "good", at_risk: "warn", miss: "bad" };
const Tag = ({ tone, children }: { tone: string; children: string }) => <span className={`tag ${tone}`}>{children}</span>;

class Refused extends Error {}

async function call<T>(path: string, body: unknown): Promise<T> {
  let res: Response, data;
  try {
    res = await fetch(path, { method: "POST", body: JSON.stringify(body), signal: AbortSignal.timeout(20_000) });
    data = await res.json();
  } catch {
    throw new Error("The demo server did not answer. Your plan is kept. Try again in a moment.");
  }
  if (!res.ok) throw new Refused(data.error);
  return data;
}

function headline(rows: Row[]): string {
  const wrong = rows.find((r) => r.reported.status === "green" && r.asReported.verdict !== "on_track");
  return wrong
    ? `${wrong.team} reports green. Its own records give it a ${wrong.asReported.chance} in 100 chance of making its ${longDate(wrong.date)} date.`
    : "The records back every green report.";
}

export function App() {
  const [rows, setRows] = useState<Row[]>([]);
  const [plans, setPlans] = useState<View["plans"]>({});
  const [open, setOpen] = useState<Detail>();
  const [note, setNote] = useState<Note>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const section = useRef<HTMLElement>(null);
  const turn = useRef(0);

  /** Runs one action. An answer that arrives after a newer action has started is dropped. */
  const run = useCallback(async (name: string, work: () => Promise<() => void>) => {
    const mine = ++turn.current;
    setBusy(name);
    setError("");
    try {
      const done = await work();
      if (mine === turn.current) done();
    } catch (e) {
      if (mine === turn.current) setError((e as Error).message);
    } finally {
      if (mine === turn.current) setBusy("");
    }
  }, []);

  const fetchView = useCallback(async (view: View, known?: Detail) => {
    const [review, detail] = await Promise.all([
      call<{ rows: Row[] }>("/api/review", { plans: view.plans }),
      known ?? (view.team ? call<Detail>(`/api/milestones/${view.team}`, planOf(view.plans, view.team)) : undefined),
    ]);
    return () => {
      setRows(review.rows);
      setPlans(view.plans);
      setOpen(detail);
      setNote(undefined);
    };
  }, []);

  const load = useCallback(() => run("load", async () => {
    try {
      return await fetchView(readView(location.search));
    } catch (e) {
      if (!(e instanceof Refused)) throw e;
      const show = await fetchView({ plans: {} });
      return () => {
        history.replaceState(null, "", "/");
        show();
        setError("That link holds a plan this demo does not allow. Here are the reports as filed.");
      };
    }
  }), [run, fetchView]);

  useEffect(() => {
    load();
    addEventListener("popstate", load);
    return () => removeEventListener("popstate", load);
  }, [load]);
  useEffect(() => { section.current?.scrollIntoView(); }, [open?.id]);

  const go = (name: string, view: View, known?: Detail) => run(name, async () => {
    const show = await fetchView(view, known);
    return () => {
      const to = writeView(view);
      if (to !== (location.search || "/")) history.pushState(null, "", to);
      show();
    };
  });
  const change = (d: Detail, plan: Partial<Plan>) =>
    go("plan", { team: d.id, plans: { ...plans, [d.id]: { ...planOf(plans, d.id), ...plan } } });
  const cut = (d: Detail) => run("cut", async () => {
    const found = await call<Detail>(`/api/milestones/${d.id}/cut`, planOf(plans, d.id));
    const view = { team: d.id, plans: { ...plans, [d.id]: { ...planOf(plans, d.id), changes: found.changes } } };
    const show = await fetchView(view, found);
    return () => {
      const to = writeView(view);
      if (to !== location.search) history.pushState(null, "", to);
      show();
    };
  });
  const write = (d: Detail) => run("note", async () => {
    const written = await call<Note>(`/api/milestones/${d.id}/note`, planOf(plans, d.id));
    return () => setNote(written);
  });

  return (
    <main>
      <header>
        <p className="eyebrow">Monday delivery review for the head of several product teams · invented data</p>
        <button className="quiet" disabled={!!busy} onClick={() => go("reset", { plans: {} })}>Reset sample data</button>
      </header>
      <h1>{rows.length ? headline(rows) : error ? "The review could not be loaded." : "Loading the review…"}</h1>
      <p className="lead">
        This page checks each team's status report against its tickets, releases and defects. When the date will not hold, it finds the
        scope cut that makes it and costs schools the least. {rows.length > 0 && <>Start with <strong>{checkLabel(rows[0].team)}</strong>.</>}
      </p>
      {!rows.length && error && <button onClick={load}>Try again</button>}

      {rows.length > 0 && (
        <>
          <Table cards heads={["Team and date", "Team says", "Records say", "", "Cycle time", "Predictability", "Change failure rate", "Escaped defects"]}
            rows={rows.map((r) => ({
              key: r.id,
              current: open?.id === r.id,
              cells: [
                <><strong>{r.team}</strong><br />{r.name}<br /><span className="muted">{longDate(r.date)}</span></>,
                <Tag tone={TONE[r.reported.status]}>{STATUS[r.reported.status]}</Tag>,
                <><Tag tone={TONE[r.verdict]}>{VERDICT[r.verdict]}</Tag><br /><span className="muted">{r.chance} in 100{r.changes.length > 0 && ", with your cuts"}</span></>,
                <button disabled={!!busy} onClick={() => open?.id === r.id ? section.current?.scrollIntoView() : go("open", { team: r.id, plans })}>{checkLabel(r.team)}</button>,
                `${r.metrics.cycleDays} days`,
                `${r.metrics.predictability}%`,
                `${Math.round((100 * r.metrics.failedDeploys) / r.metrics.deploys)}% (${r.metrics.failedDeploys} of ${r.metrics.deploys})`,
                r.metrics.escaped,
              ],
            }))} />
          <details>
            <summary>How these numbers are worked out</summary>
            <ul>
              <li><strong>Records say:</strong> the remaining work is simulated 4,000 times. Each simulated week closes as many points as one of the last 8 weeks, picked at random. On track: at least 85 in 100 runs make the date. At risk: at least 50. Likely to miss: fewer.</li>
              <li><strong>Cycle time:</strong> median days from start to done, for tickets closed in the last 8 weeks.</li>
              <li><strong>Predictability:</strong> points delivered as a share of points committed, over 4 sprints.</li>
              <li><strong>Change failure rate:</strong> failed releases as a share of all releases, same 8 weeks.</li>
              <li><strong>Escaped defects:</strong> defects found in production, same 8 weeks.</li>
              <li><strong>What gets flagged:</strong> a progress claim, when the share of tickets closed is 10 or more points above the share by size. Quality, when 2 or more releases failed and they are over 15% of releases, or when more than 2 defects reached production. A claim of catching up, when the last 4 weeks closed less than 10% more than the 4 before.</li>
              <li>The teams and records are invented. The review is dated January 11, 2027. Each team's records are at the end of its check.</li>
            </ul>
          </details>
        </>
      )}

      {open && (
        <section ref={section}>
          <h2>{open.team}: {open.name}, {longDate(open.date)}</h2>
          <p>The team reports {open.reported.status}: <em>"{open.reported.said}"</em></p>
          <Table cards heads={["Check", "The report says", "The records show"]}
            rows={open.claims.map((c) => ({
              key: c.claim,
              cells: [
                <><strong>{c.claim}</strong><br /><Tag tone={CLAIM[c.state][0]}>{CLAIM[c.state][1]}</Tag></>,
                c.said ? `"${c.said}"` : <span className="muted">Not mentioned</span>,
                c.records,
              ],
            }))} />

          <div className={`verdict ${TONE[open.verdict]}`} aria-live="polite">
            <strong>{VERDICT[open.verdict]}{open.changes.length ? " with your cuts" : " at full scope"}.</strong>{" "}
            {open.chance} of 100 runs are ready by {longDate(open.date)}. 85 of 100 are ready by {longDate(open.p85)}.
            {open.changes.length > 0 && ` The cuts give up ${open.valueLost} of ${open.value} value points.`}
            {open.tried !== undefined && (open.changes.length
              ? ` ${open.tried} allowed plans were compared. This one makes the date and gives up the least value.`
              : " No cut is needed.")}
          </div>
          <div className="actions">
            <button disabled={!!busy} onClick={() => cut(open)}>Apply the smallest cut</button>
            {open.platform && (
              <button className="quiet" disabled={!!busy} onClick={() => change(open, { platformSlipped: !open.platformSlipped })}>
                {slipLabel(open.platform, open.platformSlipped)}
              </button>
            )}
            <button className="quiet" disabled={!!busy} onClick={() => write(open)}>{busy === "note" ? "Writing the note…" : "Write escalation note"}</button>
          </div>

          {note && (
            <article aria-live="polite">
              <p className="eyebrow">{note.source === "model" ? "Written by a language model" : "Written by rules, not by a language model"}</p>
              <pre>{note.text}</pre>
              <p className="muted">{note.checked}</p>
            </article>
          )}

          <h3>Work left in this release</h3>
          <p className="muted">Value is an invented score for what schools lose if the item is left out. A legal requirement cannot be cut.</p>
          <Table cards heads={["Item", "Points", "Value", "Type", "In this release", ""]}
            rows={open.items.map((i) => {
              const changed = open.changes.includes(i.id);
              const needs = i.needs.map((n) => open.items.find((x) => x.id === n)?.name).join(", ");
              const now = (full: number, lean = 0) => (changed ? `${lean} (was ${full})` : full);
              return {
                key: i.id,
                cells: [
                  <>
                    {changed ? <s>{i.name}</s> : i.name}
                    {changed && i.lean && <><br />{i.lean.name}</>}
                    <span className="muted">
                      {needs && <><br />Needs: {needs}</>}
                      {i.platform && !changed && <><br />Waits on Platform</>}
                      {i.addedAfterCommit && <><br />Added after commitment</>}
                    </span>
                  </>,
                  now(i.points, i.lean?.points),
                  now(i.value, i.lean?.value),
                  KIND[i.kind],
                  !changed ? "Yes" : i.lean ? "Smaller version" : "Deferred",
                  <button className="quiet" disabled={!!busy} aria-label={`${changed ? "Put back" : i.lean ? "Use smaller version of" : "Defer"} ${i.name}`}
                    onClick={() => change(open, { changes: changed ? open.changes.filter((c) => c !== i.id) : [...open.changes, i.id] })}>
                    {changed ? "Put back" : i.lean ? "Use smaller version" : "Defer"}
                  </button>,
                ],
              };
            })} />
          <Records of={open} />
        </section>
      )}

      {error && rows.length > 0 && (
        <div className="error" role="alert"><span>{error}</span><button className="quiet" onClick={() => setError("")}>Close</button></div>
      )}
    </main>
  );
}

function Records({ of: d }: { of: Detail }) {
  const { tickets, deploys, bugs, sprints } = d.records;
  const table = (heads: string[], cells: ReactNode[][]) => <Table heads={heads} rows={cells.map((c, i) => ({ key: String(i), cells: c }))} />;
  return (
    <details>
      <summary>Records behind this check: {tickets.length} tickets, {sprints.length} sprints, {deploys.length} releases, {bugs.length} defects</summary>
      <h4>Tickets closed in the last 8 weeks</h4>
      {table(["Ticket", "Points", "Started", "Done", "Days"], tickets.map((t) => [
        t.id, t.points, shortDate(t.started), shortDate(t.done), (Date.parse(t.done) - Date.parse(t.started)) / 86_400_000,
      ]))}
      <h4>Sprints</h4>
      {table(["Sprint", "Points committed", "Points delivered"], sprints.map((s) => [s.name, s.committed, s.delivered]))}
      <h4>Releases</h4>
      {table(["Date", "Release", "Result"], deploys.map((r) => [shortDate(r.date), r.what, r.failed ? "Failed" : "Worked"]))}
      <h4>Defects</h4>
      {table(["Date", "Defect", "Found in"], bugs.map((b) => [shortDate(b.date), b.title, b.where]))}
    </details>
  );
}

/** With `cards`, each row becomes a card on a phone, so that no column is out of sight. */
function Table({ heads, rows, cards }: { heads: string[]; cards?: boolean; rows: { key: string; current?: boolean; cells: ReactNode[] }[] }) {
  return (
    <div className={cards ? "scroll cards" : "scroll"}>
      <table>
        <thead><tr>{heads.map((h, i) => <th key={i}>{h}</th>)}</tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.key} className={r.current ? "current" : ""}>
              {r.cells.map((c, i) => <td key={i} data-head={heads[i]}><div>{c}</div></td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
