import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, call } from "./api";
import { Diff, KeyTable, Matrix, Numbers, Panel, Steps } from "./parts";
import type { ChangeRequest, Decision, Live, Report, Source } from "./types";
import { byLoss, bytes, clock, costLine, full, LIMIT, outcomeOf, verdictText } from "./view";

type Say = { ok: boolean; text: string };
const go = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });
const message = (e: unknown) => (e instanceof Error ? e.message : String(e));

// A reload keeps this visitor's live system. Storage can be switched off in a browser; then a reload starts fresh.
const kept = {
  get: () => { try { return sessionStorage.getItem("live") ?? undefined; } catch { return undefined; } },
  set: (id?: string) => { try { if (id) sessionStorage.setItem("live", id); else sessionStorage.removeItem("live"); } catch { /* nothing to keep */ } },
};

const TOUR = [
  { at: "theft", title: "Show me the theft", text: "The shortest attack with the operations key alone: each step, its hour, the rule that allowed it, the loss so far." },
  { at: "live", title: "Run it on the live system", text: "A thief process gets the real key file and does those steps against four running services. It takes about 50 seconds. Watch both losses." },
  { at: "fix", title: "Fix the design", text: "Press Give the second signature to the treasury. Then press Run it on the live system again, just above: step 3 is refused." },
  { at: "changes", title: "Changes from agents", text: "Press Check on the five changes. Three are blocked, one needs a person, one passes." },
  { at: "log", title: "Change the log", text: "Press Change one old line: the check names the line. If no system is running, press Start a live system to get a log first." },
];

export function App() {
  const [source, setSource] = useState<Source>("deployed");
  const [report, setReport] = useState<Report>();
  const [stolen, setStolen] = useState<string[]>(["operations"]);
  const [fix, setFix] = useState("");
  const [sample, setSample] = useState("");
  const [problem, setProblem] = useState("");
  const [tour, setTour] = useState<number>();
  const [liveId, setLiveId] = useState<string>();
  const [live, setLive] = useState<Live>();
  const [starting, setStarting] = useState(false);
  const [liveSay, setLiveSay] = useState<Say>();
  const [logSay, setLogSay] = useState<Say>();
  const [editor, setEditor] = useState<string>();
  const [editorSay, setEditorSay] = useState("");
  const [computing, setComputing] = useState(false);
  const [changes, setChanges] = useState<ChangeRequest[]>([]);
  const [decisions, setDecisions] = useState<Record<string, Decision>>({});
  const current = useRef<string | undefined>(undefined);
  current.current = liveId;

  const show = useCallback(async (name: "deployed" | "fixed") => {
    setProblem("");
    try {
      const r = await call<Report>("GET", `/sample/${name}`);
      setReport(r); setSource(name); setFix(r.fix ?? ""); setSample(r.description ?? "");
      setStolen((s) => (s.every((id) => r.rows.some((x) => x.id === id)) ? s : ["operations"]));
    } catch (e) { setProblem(message(e)); }
  }, []);

  useEffect(() => {
    void (async () => {
      const id = kept.get();
      const old = id ? await call<Live>("GET", `/live/${id}`).catch(() => undefined) : undefined;
      if (old) {
        if (old.run.stolen.length > 0) setStolen(old.run.stolen);
        setLive(old); setLiveId(id);
      } else kept.set();
      await show(old?.run.design === "fixed" ? "fixed" : "deployed");
    })();
    call<ChangeRequest[]>("GET", "/changes").then(setChanges, (e) => setProblem(message(e)));
  }, [show]);

  useEffect(() => {
    if (!liveId) return;
    let stop = false;
    const look = async () => {
      let wait = 400;
      try {
        const v = await call<Live>("GET", `/live/${liveId}`);
        if (stop) return;
        setLive(v);
        if (v.run.finished) wait = 800;
      } catch (e) {
        if (stop) return;
        if (e instanceof ApiError && e.gone) {
          setLiveId(undefined); kept.set();
          setLiveSay({ ok: true, text: "The live system has ended. The last numbers stay on the page." });
          return;
        }
      }
      setTimeout(look, wait);
    };
    void look();
    return () => { stop = true; };
  }, [liveId]);

  const start = async (keys: string[], design = source) => {
    if (starting) return;
    setStarting(true); setLiveSay(undefined); setLogSay(undefined); setLive(undefined);
    try {
      const r = await call<{ id: string }>("POST", "/live", { design, stolen: keys, replaces: current.current ?? null });
      setLiveId(r.id); kept.set(r.id);
    } catch (e) {
      setLiveSay({ ok: false, text: message(e) });
      setLiveId(undefined); kept.set();
    }
    setStarting(false);
  };

  const press = async (action: string, say: (s: Say) => void) => {
    try { say(await call<Say>("POST", `/live/${liveId}/${action}`)); } catch (e) { say({ ok: false, text: message(e) }); }
  };

  const changeLine = async () => {
    try {
      const changed = await call<Say>("POST", `/live/${liveId}/change-log-line`);
      const found = await call<Say>("POST", `/live/${liveId}/check-log`);
      setLogSay({ ok: found.ok, text: `${changed.text} The check: ${found.text}` });
    } catch (e) { setLogSay({ ok: false, text: message(e) }); }
  };

  const check = async (id: string) => {
    try {
      const d = await call<Decision>("POST", `/changes/${id}/check`);
      setDecisions((all) => ({ ...all, [id]: d }));
    } catch (e) { setProblem(message(e)); }
  };

  const describe = async () => {
    if (editor === undefined) return;
    setComputing(true); setEditorSay("");
    try {
      const r = await call<Report>("POST", "/describe", editor);
      setReport(r); setSource("own");
      const worst = byLoss(r.rows)[0];
      if (worst) setStolen([worst.id]);
      setEditorSay("Computed. The table, the matrix and the attack show your keys now.");
      go("keys");
    } catch (e) { setEditorSay(message(e)); }
    setComputing(false);
  };

  const reset = async () => {
    if (liveId) await call("DELETE", `/live/${liveId}`).catch(() => undefined);
    kept.set(); setLiveId(undefined); setLive(undefined); setLiveSay(undefined); setLogSay(undefined); setEditor(undefined);
    setEditorSay(""); setDecisions({}); setTour(undefined); setStolen(["operations"]);
    await show("deployed");
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const theft = () => { setTimeout(() => go("theft"), 50); };
  const openTour = (n: number) => {
    setTour(n);
    if (n < 2 && source !== "deployed") void show("deployed");
    if (n < 3) setStolen(["operations"]);
    setTimeout(() => go(TOUR[n].at), 80);
  };

  const outcome = report && outcomeOf(report, stolen);
  const title = (id: string) => report?.rows.find((r) => r.id === id)?.title ?? id;
  const names = stolen.map(title).join(" and the ");
  const running = !!liveId && !!live && !live.run.finished;
  const told = live && live.run.design === source && live.run.stolen.join() === stolen.join() ? live : undefined;
  const size = bytes(editor ?? "");

  return (
    <main className={tour !== undefined ? "with-tour" : ""}>
      <header>
        <h1>If one key is stolen, what can it cost?</h1>
        <p className="lead">An invented company issues digital tokens, each backed by one bond worth 1.00. A few keys control them. This page tries every move a thief could make with a stolen key.</p>
        <p className="sentence" aria-live="polite">{report ? report.sentence : problem ? "" : "Searching..."}</p>
        {report && <p className="cost">{costLine(report)}</p>}
        <p className="scope">
          "Enough" means enough for a token without a bond, or for an admin change that nobody cancels. True within this description, up to {report?.hours ?? 72} hours, one and two keys.
          {report && <> Searched {report.states.toLocaleString("en-US")} states in {report.searches} searches, {report.ms} ms.</>}
        </p>
        <div className="actions">
          <button className="main" onClick={theft}>Show me the theft</button>
          <button onClick={() => { setEditor((t) => t ?? sample); setTimeout(() => go("editor"), 50); }}>Describe your own keys</button>
          <button className="quiet" onClick={() => openTour(0)}>3-minute tour</button>
          <button className="quiet" onClick={() => void reset()}>Reset sample data</button>
        </div>
      </header>
      {problem && <p role="alert">{problem}</p>}

      {report && (
        <>
          <div id="keys" className="two">
            <Panel id="table" title="Each key alone" side={<span className="tag">{source === "own" ? "your description" : source === "fixed" ? "after the fix" : "as deployed"}</span>}>
              <KeyTable report={report} stolen={stolen} pick={(s) => { setStolen(s); theft(); }} />
            </Panel>
            <Panel id="pairs" title="Two keys together">
              <Matrix report={report} stolen={stolen} pick={(s) => { setStolen(s); theft(); }} />
              <p className="note">Largest loss for each pair; on the diagonal, the key alone. "!" marks tokens without a bond. Press a number to see the attack.</p>
              <p className="note"><b>Smallest sets that are enough:</b> {report.smallest_sets.length === 0 ? "none with up to two keys" : report.smallest_sets.map((s) => s.map((id) => title(id).replace(/ key$/, "")).join(" + ") || "nothing needed").join("; ")}.</p>
              {report.read_as_allowed.length > 0 && <p className="note"><b>Read as allowed:</b> {report.read_as_allowed.join("; ")}</p>}
            </Panel>
          </div>

          <Panel id="theft" title={`The theft: the ${names}`} side={outcome && <span className="tag">largest loss {full(outcome.loss)}</span>}>
            {outcome && outcome.steps.length > 0 && !(told?.run.outcome) && <Steps outcome={outcome} />}
            {told?.run.outcome && (
              <>
                {told.run.found_in !== told.run.design && <p className="note">These are the steps the search found in the design as deployed, tried against the fixed one.</p>}
                <Steps outcome={told.run.outcome} told={told.run.told} />
              </>
            )}
            {outcome && outcome.steps.length === 0 && !told?.run.outcome && (
              <p>The search found no attack here that brings the thief anything. {outcome.ends}{source === "fixed" && stolen.join() === "operations" && " You can still send the thief with the steps that worked before the fix."}</p>
            )}
            {outcome && outcome.steps.length > 0 && <p className="end"><b>How it ends:</b> {outcome.ends}</p>}
          </Panel>

          <Panel id="live" title="On the live system" side={liveId && live ? <span className="tag">ends in {live.seconds_left} s</span> : undefined}>
            <p>
              Four processes: the <b>ledger</b> stands in for a token contract, the <b>signer</b> for a cloud key service, the <b>custodian</b> signs what bonds it holds, the <b>watcher</b> compares and pauses.
              They get new keys for each visitor. The thief is a fifth process with the stolen key file and nothing else. One hour runs as one second.
            </p>
            <div className="actions">
              {source !== "own" && <button className="main" disabled={starting || running || (outcome?.steps.length === 0 && !(source === "fixed" && stolen.join() === "operations"))} onClick={() => void start(stolen)}>{running ? "The thief is at work" : "Run it on the live system"}</button>}
              {source !== "own" && <button className="quiet" disabled={starting || !!liveId} onClick={() => void start([])}>Start it without a thief</button>}
              {source === "own" && <p className="note">Only the sample can be run here. For your keys, the same steps can be run against a local copy of your own contracts and signer.</p>}
            </div>
            {starting && <p aria-live="polite">Making new keys and starting four services...</p>}
            {liveSay && <p className={liveSay.ok ? "say" : "say bad"} aria-live="polite">{liveSay.text}</p>}
            {live && (
              <>
                <Numbers live={live} />
                {live.run.problem && <p role="alert">{live.run.problem}</p>}
                <p className={live.minting.startsWith("Open:") ? "say" : "say bad"}><b>New tokens:</b> {live.minting}</p>
                <div className="actions">
                  <button className="quiet" disabled={!liveId || !live.custodian_answers} onClick={() => void press("silence-custodian", setLiveSay)}>The custodian goes silent</button>
                  <button className="quiet" disabled={!liveId || live.custodian_answers} onClick={() => void press("start-custodian", setLiveSay)}>The custodian answers again</button>
                  <button className="quiet" disabled={!liveId || !live.watcher_runs} onClick={() => void press("kill-watcher", setLiveSay)}>Kill the watcher</button>
                  <button className="quiet" disabled={!liveId || live.watcher_runs} onClick={() => void press("start-watcher", setLiveSay)}>Start the watcher again</button>
                  <button className="quiet" disabled={!liveId} onClick={() => void press("mint", setLiveSay)}>Create 1,000 tokens with a bond</button>
                </div>
                <details open><summary>What the ledger did</summary>
                  <ul className="journal">{live.journal.filter((e) => e.what !== "price").slice(-12).map((e, i) => <li key={i}><span>{clock(e.minute)}</span> {e.text}</li>)}
                    {live.journal.every((e) => e.what === "price") && <li>Nothing yet.</li>}</ul>
                </details>
              </>
            )}
          </Panel>

          <Panel id="fix" title="Fix the design" side={<span className="tag">{source === "fixed" ? "applied" : "one line"}</span>}>
            <p>The design gives the second signature of the emergency price to the treasury. In Terraform it points at the operations key, and the CI role that agents use may ask that key to sign.</p>
            <Diff text={fix} />
            <div className="actions">
              <button className="main" disabled={source === "fixed"} onClick={() => { setStolen(["operations"]); void show("fixed"); }}>Give the second signature to the treasury</button>
              <button className="quiet" disabled={source === "deployed"} onClick={() => void show("deployed")}>Back to the design as deployed</button>
            </div>
            {source === "fixed" && <p className="say">{report.sentence} Now press <b>Run it on the live system</b> again: step 3 is refused.</p>}
          </Panel>

          <Panel id="changes" title="Changes from agents">
            <p>Five pull requests against the fixed design. One rule: no change may lower the number of keys a thief needs, or raise what one key can cost, without a person agreeing. The check reads the Terraform plan of each change, and answers with an exit code and JSON.</p>
            {changes.map((c) => <Change key={c.id} change={c} decision={decisions[c.id]} check={() => check(c.id)} />)}
          </Panel>

          <Panel id="log" title="The log of the signing service">
            <p>Each decision to sign is one line, and each line contains the hash of the line before. The thief with a copied key file does not appear here: the log shows who asked the signer, not who has a copy.</p>
            {live && live.log.length > 0 ? (
              <>
                <div className="scroll">
                  <table className="log"><thead><tr><th>Line</th><th>Hour</th><th>Who asked</th><th>Key</th><th>To do</th><th>Decision</th><th>Hash before</th><th>Hash</th></tr></thead>
                    <tbody>{live.log.map((l) => <tr key={l.n}><td>{l.n}</td><td>{l.hour}</td><td>{l.who}</td><td>{l.key}</td><td>{l.what}</td><td>{l.decision}</td><td><code>{l.before.slice(0, 8)}</code></td><td><code>{l.hash.slice(0, 8)}</code></td></tr>)}</tbody></table>
                </div>
                <p className="note">The first {live.log.length} of {live.log_lines} lines.</p>
                <div className="actions">
                  <button className="main" disabled={!liveId} onClick={() => void changeLine()}>Change one old line</button>
                  <button disabled={!liveId} onClick={() => void press("check-log", setLogSay)}>Check the log</button>
                  <button className="quiet" disabled={!liveId} onClick={() => void press("rewrite-log", setLogSay)}>Rewrite a whole copy</button>
                  {!liveId && <button disabled={starting || source === "own"} onClick={() => void start([])}>Start a live system to get a log</button>}
                </div>
              </>
            ) : (
              <div className="actions"><button disabled={starting || source === "own"} onClick={() => void start([])}>Start a live system to get a log</button></div>
            )}
            {logSay && <p className={logSay.ok ? "say" : "say bad"} aria-live="polite">{logSay.text}</p>}
            <p className="note">What the chain alone does not protect against: somebody who can rewrite the whole log and its last hash. That is why the signer also sends the last hash to the custodian, about every eight lines. The signer cannot change it there. Lines after the last copy are not covered.</p>
          </Panel>

          {editor !== undefined && (
            <Panel id="editor" title="Describe your own keys" side={<button className="quiet" onClick={() => setEditor(undefined)}>Close</button>}>
              <p><b>Names only, never a key.</b> The text goes to the server, is searched and forgotten; it is not stored. The sample is a start. Two names for one key: add <code>same_key_as = "operations"</code>. Without a Terraform plan, this page believes what the file says about who holds what; the command line reads the plan too.</p>
              <label htmlFor="text">Description file, at most 100 KB</label>
              <textarea id="text" spellCheck={false} rows={26} value={editor} onChange={(e) => setEditor(e.target.value)} />
              <div className="actions">
                <button className="main" disabled={computing} onClick={() => void describe()}>{computing ? "Searching..." : "Compute the losses"}</button>
                <button className="quiet" onClick={() => setEditor(sample)}>Put the sample back</button>
                <span className={size > LIMIT ? "no" : "note"}>{(size / 1024).toFixed(1)} of 100 KB</span>
              </div>
              {editorSay && <pre className="message" aria-live="polite">{editorSay}</pre>}
              <p className="note">In your repository: <code>lossmap check --base main</code></p>
            </Panel>
          )}

          <Panel id="limits" title="What this does not say">
            <ul className="plain">
              <li>Faults in the code of a token contract, a dishonest custodian, and thieves with three or more keys (the command line searches three).</li>
              <li>More than {report.hours} hours. Nobody takes a key away from the thief in that time, so the loss is what limits and alarms alone allow.</li>
              <li>Approved customers are known and do not help the thief. If one may, give the mint key the power <code>approve</code> too.</li>
              <li>Conditions in cloud policies that the tool does not know. They are read as allowed and listed.</li>
              <li>No language model is asked: this answer has to be the same every time.</li>
            </ul>
          </Panel>
        </>
      )}

      {tour !== undefined && (
        <aside className="tour" aria-label="Tour">
          <div><b>{tour + 1} of {TOUR.length}: {TOUR[tour].title}</b><p>{TOUR[tour].text}</p></div>
          <div className="actions">
            {tour > 0 && <button className="quiet" onClick={() => openTour(tour - 1)}>Back</button>}
            {tour < TOUR.length - 1 && <button onClick={() => openTour(tour + 1)}>Next</button>}
            <button className="quiet" onClick={() => setTour(undefined)}>End tour</button>
          </div>
        </aside>
      )}
    </main>
  );
}

function Change({ change, decision, check }: { change: ChangeRequest; decision?: Decision; check: () => Promise<void> }) {
  const [busy, setBusy] = useState(false);
  return (
    <article className="change">
      <div className="head">
        <div><h3>{change.title}</h3><p className="note">"{change.says}"</p></div>
        <div className="actions">
          {decision && <span className={`verdict ${decision.verdict}`}>{verdictText(decision)}</span>}
          <button disabled={busy} aria-label={`Check: ${change.title}`} onClick={async () => { setBusy(true); await check(); setBusy(false); }}>{busy ? "Checking..." : "Check"}</button>
        </div>
      </div>
      <details><summary>The change</summary><Diff text={change.diff} /></details>
      {decision && (
        <>
          <ul className="plain">{decision.reasons.map((r) => <li key={r}>{r}.</li>)}</ul>
          <p className="note">Exit code {decision.exit_code}. {decision.states.toLocaleString("en-US")} states, {decision.ms} ms.</p>
          {decision.attack && <details open><summary>The attack with: {decision.attack.stolen.map((s) => s.replace("login:", "login ")).join(" + ")}</summary><Steps outcome={{ ...decision.attack, steps: decision.attack.steps.slice(0, 12) }} />
            {decision.attack.steps.length > 12 && <p className="note">And {decision.attack.steps.length - 12} more lines, in the JSON. Loss at the end: {full(decision.attack.loss)}.</p>}</details>}
          <details><summary>JSON for the agent</summary><pre className="message">{JSON.stringify(decision, null, 2)}</pre></details>
        </>
      )}
    </article>
  );
}
