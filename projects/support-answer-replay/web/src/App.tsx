import { useCallback, useEffect, useRef, useState } from "react";
import { call, get } from "./api";
import { Ask, type AskForm } from "./Ask";
import { Own } from "./Own";
import { Quality } from "./Quality";
import { Answer, Headline, List } from "./Replay";
import { Tour, type TourStep } from "./Tour";
import type { Detail, Exchange, Overview, Repair, Report } from "./types";
import { atStart, plain, shortBuild, worstRun } from "./view";

const TABS = { replay: "Replay", ask: "Ask as an assistant", own: "Your own app", quality: "Test questions" };
type Tab = keyof typeof TABS;
const FIRST = "8.4.0";
const STOLEN = "someone stole my phone, block it";
const VOICEMAIL = "I want my voicemails as text";

export function App() {
  const [tab, setTab] = useState<Tab>("replay");
  const [o, setO] = useState<Overview | null>(null);
  const [report, setReport] = useState<Report | null>(null);
  const [detail, setDetail] = useState<Detail | null>(null);
  const [repair, setRepair] = useState<Repair | null>(null);
  const [refusal, setRefusal] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [phoneOpen, setPhoneOpen] = useState(false);
  const [showShorter, setShowShorter] = useState(false);
  const [form, setForm] = useState<AskForm>({ question: STOLEN, build: FIRST, facts: {} });
  const [exchange, setExchange] = useState<Exchange | null>(null);
  const [touring, setTouring] = useState(false);
  const panel = useRef<HTMLDivElement>(null);

  const refresh = useCallback(async () => {
    const next = await get<Overview>("/api/overview");
    setO(next);
    return next;
  }, []);
  useEffect(() => { refresh().catch((e) => setError(e.message)); }, [refresh]);

  /** Runs one action, shows its failure, and tells the tour whether it worked. */
  const act = async (work: () => Promise<unknown>) => {
    setBusy(true); setError("");
    try { await work(); return true; } catch (e) { setError((e as Error).message); return false; } finally { setBusy(false); }
  };

  /** On a phone the result is below what was pressed. */
  const bring = (find: () => Element | null) => {
    if (matchMedia("(max-width: 820px)").matches) setTimeout(() => find()?.scrollIntoView(), 50);
  };
  const open = async (id: string, build: string, show = true) => {
    const d = await get<Detail>(`/api/builds/${build}/answers/${id}`);
    setDetail(d); setRepair(d.repair); setRefusal(""); setShowShorter(false); setPhoneOpen(show);
    if (show) bring(() => panel.current);
    return d;
  };
  const replay = async (build: string, first?: string) => {
    setTab("replay");
    const r = await call<Report>(`/api/builds/${build}/replay`);
    setReport(r);
    await open(first ?? r.answers[0].id, build, Boolean(first));
    return r;
  };
  const publish = async (build: string) => {
    setTab("replay");
    await call(`/api/builds/${build}/publish`);
    await refresh();
    await replay(build, detail?.answer);
  };
  const find = async (id: string) => { setRepair(await call<Repair>(`/api/answers/${id}/repair`)); await refresh(); };
  const decide = async (r: Repair, decision: "approve" | "reject" | "redraft") => {
    setRefusal("");
    try {
      const next = await call<Repair>(`/api/repairs/${r.id}/${decision}`);
      if (next.status === "waiting") setRepair(next);
      else await replay(next.current_build, r.answer_id);
    } catch (e) {
      // The refusal belongs next to the button that caused it, with the repair still open.
      setRefusal((e as Error).message);
      const waiting = (await refresh()).waiting.find((w) => w.id === r.id);
      if (!waiting) throw e;
      setRepair(waiting);
    }
    await refresh();
  };
  const ask = async (f: AskForm, conversation?: string) => {
    setTab("ask"); setForm({ ...f, facts: conversation ? form.facts : f.facts });
    setExchange(await call<Exchange>("/api/ask", { ...f, conversation_id: conversation }));
    bring(() => document.getElementById("reply"));
    await refresh();
  };
  const reset = async () => {
    setO(await call<Overview>("/api/reset"));
    setReport(null); setDetail(null); setRepair(null); setRefusal(""); setExchange(null);
    setForm({ question: STOLEN, build: FIRST, facts: {} });
  };

  if (!o) return <main>{error ? <p role="alert">{error}</p> : <p>Loading</p>}</main>;
  const build = o.current;
  const fresh = atStart(o, FIRST);
  const waiting = async (id: string) => {
    const r = (await refresh()).waiting.find((w) => w.answer_id === id);
    if (!r) throw new Error("There is no waiting repair. Leave the tour, press Reset sample data and start again.");
    return r;
  };
  const again = async (id: string, decision: "approve" | "redraft") => {
    setTab("replay");
    const r = await waiting(id);
    if (detail?.answer !== id) await open(id, build);
    setRepair(r);
    await decide(r, decision);
  };
  const reply = exchange?.reply;
  const said = reply ? `The reply for build ${reply.build}: ${reply.status === "steps"
    ? `${reply.steps.join(" ").replaceAll("**", "")} (version ${reply.evidence?.version})` : reply.message}` : "";
  const s = report?.summary;
  const old = detail?.runs[worstRun(detail.runs)];
  const steps: TourStep[] = [
    { button: `Replay ${o.answers} answers on build ${shortBuild(FIRST)}`, before: "A new build is out. Carry out every written answer on it.",
      after: s ? `${s.wrong} of ${s.answers} answers now end in the wrong place. A check of the words alone passes ${s.wrong_passed_by_words} of these ${s.wrong}.` : "",
      run: () => replay(FIRST) },
    { button: "Open Lost phone", before: "One of them stops a stolen phone from being used.",
      after: old ? `The phone follows the old steps and ends on “${old.frames.at(-1)?.notice ?? old.frames.at(-1)?.title}”. Wanted: ${plain(old.wanted)}. Got: ${plain(old.got)}.` : "", run: () => open("A-15", FIRST) },
    { button: "Find a route that works", before: "Look for steps that do stop the line.",
      after: `The new steps: ${repair?.controls.join(", ") ?? ""}. The phone walks them to the goal.`, run: () => find("A-15") },
    { button: "Why not a shorter route?", before: "The shortest route is not always safe. Look at Wi-Fi calling.",
      after: repair?.refused ? `Refused: ${repair.refused.controls.join(", ")}. It would also change ${repair.refused.would_change.map(plain).join(", ")}.` : "",
      run: async () => { await open("A-07", FIRST); await find("A-07"); setShowShorter(true); } },
    { button: "Ask for build 8.4.0", before: "Now be the AI assistant. Nobody has approved the repair for the lost phone yet.",
      after: `${said} The question is now in the list of gaps.`, run: () => ask({ question: STOLEN, build: FIRST, facts: {} }) },
    { button: "Publish build 8.4.1", before: "Before anyone approves the repair, the next build comes out.",
      after: `The current build is now ${build}. The waiting repair was checked on ${FIRST}.`,
      run: async () => { await publish("8.4.1"); await open("A-15", "8.4.1"); } },
    { button: "Approve", before: "Try to approve the repair that is waiting.",
      after: refusal ? `${refusal} Nothing was published.` : "It was accepted.", run: () => again("A-15", "approve") },
    { button: "Replay and draft again", before: "The repair has to be checked on the build that is out now.",
      after: `Checked on ${repair?.build ?? ""}. The steps are now: ${repair?.controls.join(", ") ?? ""}.`, run: () => again("A-15", "redraft") },
    { button: "Approve", before: "Approve the repair for the current build.",
      after: `Lost phone is now version ${detail?.version ?? ""}, and an assistant may use it.`, run: () => again("A-15", "approve") },
    { button: "Ask for build 8.4.1", before: "Ask the same question again.", after: said,
      run: () => ask({ question: STOLEN, build: "8.4.1", facts: {} }) },
    { button: "Ask for build 8.3.0", before: "Some customers still have the old build. The old steps are right for them.", after: said,
      run: () => ask({ question: STOLEN, build: "8.3.0", facts: {} }) },
    { button: "Ask about voicemail", before: "Here the answer depends on the customer.", after: said,
      run: () => ask({ question: VOICEMAIL, build: "8.4.1", facts: {} }) },
    { button: "Answer: monthly", before: "Tell the tool the customer has a monthly plan.", after: said,
      run: () => ask({ question: VOICEMAIL, build: "8.4.1", facts: { plan: "monthly" } }, reply?.conversation_id ?? undefined) },
    { button: "Answer: prepaid", before: "Now the same question for a prepaid customer.", after: said,
      run: async () => {
        const first = await call<Exchange>("/api/ask", { question: VOICEMAIL, build: "8.4.1" });
        await ask({ question: VOICEMAIL, build: "8.4.1", facts: { plan: "prepaid" } }, first.reply.conversation_id ?? undefined);
      } },
  ];

  return (
    <main className={touring ? "touring" : ""}>
      <header>
        <h1>Build {shortBuild(build)} is out. Which support answers are now wrong?</h1>
        <p>Every written answer is carried out on the new build. An answer passes only if it ends where it promised.</p>
        <div className="row">
          <button className="main" disabled={busy} onClick={() => act(() => replay(build))}>
            Replay {o.answers} answers on build {shortBuild(build)}</button>
          <button className="quiet" onClick={() => setTouring(true)} disabled={touring}>3-minute tour</button>
          {o.next && <button className="quiet" disabled={busy} onClick={() => act(() => publish(o.next!))}>Publish build {o.next}</button>}
          <button className="quiet" disabled={busy} onClick={() => act(reset)}>Reset sample data</button>
        </div>
      </header>
      <nav className="tabs" aria-label="Pages">
        {(Object.keys(TABS) as Tab[]).map((t) => (
          <button key={t} aria-current={t === tab ? "page" : undefined} onClick={() => setTab(t)}>{TABS[t]}</button>))}
      </nav>
      {error && <p role="alert">{error}</p>}

      {tab === "replay" && (report ? (
        <>
          <Headline report={report} />
          <div className="work">
            <List report={report} chosen={detail?.answer} open={(id) => act(() => open(id, report.build))} />
            <div className="card sticky" ref={panel}>
              {detail && <Answer detail={detail} repair={repair} busy={busy} current={build} refusal={refusal} phoneOpen={phoneOpen}
                setPhoneOpen={setPhoneOpen} showShorter={showShorter} setShowShorter={setShowShorter}
                find={() => act(() => find(detail.answer))} decide={(d) => act(() => decide(repair!, d))} />}
            </div>
          </div>
        </>
      ) : (
        <section className="card">
          <p>Northbeam is an invented phone company app with {o.answers} written support answers. Each was approved on
            build {shortBuild(o.builds[0].build)}. Then the app changed.</p>
          <div className="three">
            <div><h2>1. Replay</h2><p>Carry out the steps of every answer on the new build. The list shows which ones no longer end where
              they should, and a phone shows where each one goes wrong.</p></div>
            <div><h2>2. Repair</h2><p>Search for steps that do reach the goal. You approve them as the reviewer. Nobody gets them before
              that.</p></div>
            <div><h2>3. Ask</h2><p>An AI assistant asks for one exact build. It gets approved steps, one question back, or an honest
              “no verified answer”.</p></div>
          </div>
        </section>
      ))}
      {tab === "ask" && <Ask overview={o} form={form} setForm={setForm} exchange={exchange} busy={busy}
        send={(f, c) => act(() => ask(f, c))} />}
      {tab === "own" && <Own library={o.library} />}
      {tab === "quality" && <Quality />}
      {touring && <Tour steps={steps} fresh={fresh} busy={busy} act={act} reset={reset} leave={() => setTouring(false)} />}
      <footer>Northbeam and its customers are invented. You work on your own copy of the sample data.
        {o.model ? " A model may word a repair; code checks it." : " No model is used here: code decides every verdict, and templates word the repairs."}</footer>
    </main>
  );
}
