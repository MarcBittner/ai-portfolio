import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, call, type About, type Edit, type LenderRule, type Rules, type Run } from "./api";
import { Causes } from "./Causes";
import { DecisionPanel } from "./Decision";
import { DefinitionForm } from "./DefinitionForm";
import { keep, readKept } from "./kept";
import { OwnFiles } from "./OwnFiles";
import { People } from "./People";
import { Person } from "./Person";
import { Progress } from "./Progress";
import { Tour } from "./Tour";
import { useRun } from "./useRun";

export type Tab = "suppliers" | "definitions";
export const ALL_ON: Rules = { direction: true, join_pending: true, own_transfers: true };
const SAMPLE_FIRST = { suppliers: "P-014", definitions: "P-052" };
const reveal = (id: string) => setTimeout(() => document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" }), 60);

export function App() {
  const [about, setAbout] = useState<About | null>(null);
  const [tab, setTab] = useState<Tab>("suppliers");
  const [ids, setIds] = useState<Record<Tab, string | null>>({ suppliers: null, definitions: null });
  const [open, setOpen] = useState<Record<Tab, string | null>>({ suppliers: null, definitions: null });
  const [rules, setRules] = useState<Rules>({ direction: false, join_pending: false, own_transfers: false });
  const [lender, setLender] = useState<LenderRule>({ min_income: "3500", max_days_below_zero: 5 });
  const [edit, setEdit] = useState<Edit | null>(null);
  const [own, setOwn] = useState(false);
  const [tour, setTour] = useState<number | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [resets, setResets] = useState(0);
  const mine = useRef<string[]>([]);

  const toSample = useCallback((a: About) => {
    setResets((n) => n + 1); setIds(a.base); setRules(a.draft_rules); setLender(a.lender_rule); setEdit(a.definitions.v2!.main); setOpen({ suppliers: null, definitions: null }); setOwn(false);
  }, []);
  useEffect(() => {
    const start = async () => {
      const kept = readKept();
      const again = (t: Tab) => (kept?.ids[t] ? call<Run>(`/api/runs/${kept.ids[t]}`).catch(() => null) : null);
      const [a, suppliers, definitions] = await Promise.all([call<About>("/api/about"), again("suppliers"), again("definitions")]);
      setAbout(a); toSample(a);
      if (!kept) return;
      mine.current = kept.mine;
      setTab(kept.tab);
      setIds({ suppliers: suppliers?.id ?? a.base.suppliers, definitions: definitions?.id ?? a.base.definitions });
      setOpen({ suppliers: suppliers && kept.open.suppliers, definitions: definitions && kept.open.definitions });
      if (suppliers) setRules(suppliers.options.rules);
      if (definitions?.options.right.edit) setEdit(definitions.options.right.edit);
      const shown = kept.tab === "suppliers" ? suppliers : definitions;
      if (shown) setLender(shown.options.lender_rule);
    };
    start().catch((e: Error) => setProblem(e.message));
  }, [toSample]);
  useEffect(() => { if (about) keep({ tab, ids, open, mine: mine.current }); }, [about, tab, ids, open]);

  const gone = useCallback((e: Error) => {
    setProblem(e.message);
    // After an hour, or a restart, the page falls back to the sample.
    if (e instanceof ApiError && e.status === 404) call<About>("/api/about").then((a) => { setAbout(a); toSample(a); }).catch(() => undefined);
  }, [toSample]);
  const supplierRun = useRun(ids.suppliers, resets, gone);
  const definitionRun = useRun(ids.definitions, resets, gone);
  const run = tab === "suppliers" ? supplierRun : definitionRun;

  const started = (id: string, on: Tab) => { mine.current.push(id); setProblem(null); setIds((x) => ({ ...x, [on]: id })); };
  const attempt = async (work: () => Promise<void>) => { try { setProblem(null); await work(); } catch (e) { setProblem((e as Error).message); } };
  const compareAgain = (with_: Rules = rules) => attempt(async () => {
    setRules(with_);
    started((await call<{ id: string }>("/api/runs", { from: ids.suppliers, rules: with_, lender_rule: lender })).id, "suppliers");
  });
  const compareDefinitions = () => attempt(async () =>
    started((await call<{ id: string }>("/api/runs", { kind: "definitions", from: ids.definitions, right: { base: "v2", edit }, lender_rule: lender })).id, "definitions"));
  const stop = () => attempt(async () => { await call(`/api/runs/${run!.id}/stop-calculator`, {}); });
  const reset = () => attempt(async () => {
    await call("/api/reset", { runs: mine.current });
    mine.current = [];
    const a = await call<About>("/api/about");
    setAbout(a); toSample(a); setTab("suppliers"); setTour(null);
  });
  const show = (person: string, on: Tab = tab) => { setTab(on); setOpen((o) => ({ ...o, [on]: person })); reveal("person"); };
  const seeWhy = async () => {
    if (!run) return;
    const people = await call<{ person: string; changed: string; moved: number }[]>(`/api/runs/${run.id}/people`);
    const changes = (p: (typeof people)[number]) => p.changed === "answer" || p.changed === "reason";
    const first = people.find((p) => !run.own_files && p.person === SAMPLE_FIRST[tab] && changes(p)) ?? people.find(changes) ?? people.find((p) => p.moved) ?? people[0];
    if (first) show(first.person);
  };

  if (!about) return <main><p role={problem ? "alert" : "status"}>{problem ?? "Loading"}</p></main>;
  const busy = run?.state === "running" || run?.state === "waiting";
  const verdict = run?.summary?.verdict ?? (run?.state === "failed" ? run.error : null);
  const person = open[tab];

  return (
    <main>
      <nav>
        <span className="tabs" role="tablist">
          <button role="tab" aria-selected={tab === "suppliers"} onClick={() => setTab("suppliers")}>Compare two suppliers</button>
          <button role="tab" aria-selected={tab === "definitions"} onClick={() => setTab("definitions")}>Compare two versions of a definition</button>
        </span>
        <span className="tools">
          <button className="quiet" onClick={() => setTour(0)}>3-minute tour</button>
          <button className="quiet" onClick={() => void reset()}>Reset sample data</button>
        </span>
      </nav>
      {tour !== null && <Tour at={tour} go={setTour} run={run} actions={{
        why: () => show("P-014", "suppliers"), rules: () => { setTab("suppliers"); void compareAgain(ALL_ON); reveal("progress"); }, stop: () => void stop(),
        blank: () => show("P-090", "suppliers"), decide: () => { setTab("suppliers"); reveal("decide"); }, versions: () => show("P-052", "definitions"),
      }} />}
      {problem && <p role="alert">{problem}</p>}

      <h1>{tab === "suppliers" ? "Can we switch bank data suppliers without changing anyone's loan answer?" : "If we release a new version of a definition, whose loan answer changes?"}</h1>
      <p className="verdict" role="status">{verdict ?? "Comparing now."}</p>
      <div className="actions">
        <button onClick={() => void seeWhy()} disabled={run?.state !== "done"}>See why</button>
        {tab === "suppliers" && <button className="quiet" onClick={() => { setOwn(!own); if (!own) reveal("own"); }}>Use your own files</button>}
      </div>
      {tab === "definitions" && edit && <DefinitionForm about={about} edit={edit} onEdit={setEdit} busy={busy} compare={() => void compareDefinitions()} />}
      {run && <Causes about={about} run={run} rules={rules} onRules={setRules} lender={lender} onLender={setLender} busy={busy}
        compare={() => void (tab === "suppliers" ? compareAgain() : compareDefinitions())} />}
      <p className="note">
        {run?.own_files ? "These are your own files, kept in memory only. " : "All people are invented. "}
        {(run?.summary?.causes.length ?? 0) > 1 && "One person can be in more than one row. "}
        {tab === "suppliers" && !run?.own_files && "The importer for the new supplier starts as a first draft, with its three rules off. "}
        The lender's rule is an example you can edit: average monthly income at least 3,500 and at most 5 days below zero in 90 days.
      </p>
      {run && <Progress run={run} stop={() => void stop()} />}
      {own && tab === "suppliers" && <OwnFiles about={about} lender={lender} onStarted={(id) => { started(id, "suppliers"); setRules(ALL_ON); setOpen((o) => ({ ...o, suppliers: null })); setOwn(false); }} />}
      {person && run?.state === "done" && <Person key={`${run.id}/${person}`} about={about} run={run} person={person} close={() => setOpen((o) => ({ ...o, [tab]: null }))} />}
      {run?.state === "done" && tab === "suppliers" && <DecisionPanel key={`decision ${run.id}`} run={run} />}
      {run?.state === "done" && <People key={run.id} about={about} run={run} show={show} />}
      <footer>
        <p>
          The two formats are the transaction data of{" "}
          <a href="https://developer.mastercard.com/open-finance-us/documentation/products/manage/transaction-data/understanding-transaction-data/index.md">Mastercard Open Finance US</a>{" "}
          for the current supplier and <a href="https://docs.akoya.com/reference/transactions">FDX, as shown by Akoya</a>, for the new one. Nothing here is connected to either company.
          The FDX page says in its text that a debit on a deposit account is positive, and shows a negative one in its example. That is why one rule reads the direction from the records.
        </p>
      </footer>
    </main>
  );
}

