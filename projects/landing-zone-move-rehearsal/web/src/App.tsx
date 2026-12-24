import { useMemo, useState } from "react";
import { DayInput } from "./DayInput";
import { Detail } from "./Detail";
import { Load } from "./Load";
import { PlanView } from "./PlanView";
import { PolicyEditor } from "./PolicyEditor";
import { whyNot } from "./plan";
import { type AccountResult, type Verdict, type Workspace, rehearse } from "./rehearse";
import { sampleWorkspace } from "./sample";

export type Update = (change: (w: Workspace) => Workspace) => void;
export const VERDICT: Record<Verdict, string> = { go: "May move", stop: "Do not move", unknown: "Cannot tell yet", held: "Held back", stays: "Stays, unaffected" };
const count = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

function Row({ a, w, on, pick }: { a: AccountResult; w: Workspace; on: boolean; pick: () => void }) {
  return (
    <li>
      <button className={`row ${a.verdict}`} aria-pressed={on} onClick={pick}>
        <span className="row-top"><strong>{a.account.name}</strong><span className={`tag ${a.verdict}`}>{VERDICT[a.verdict]}</span></span>
        {a.moving && <span className="route">{a.from.name} → {a.to.name}</span>}
        {a.verdict !== "stays" && <span className="reason">{whyNot(a, w)}</span>}
      </button>
    </li>
  );
}

export function App() {
  const [w, setW] = useState<Workspace>(() => sampleWorkspace(new Date().toISOString()));
  const [picked, setPicked] = useState<string | null>(null);
  const [policyId, setPolicyId] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [version, setVersion] = useState(0);
  const [said, setSaid] = useState("");
  const result = useMemo(() => rehearse(w), [w]);
  const moving = result.accounts.filter((a) => a.moving);
  const staying = result.accounts.filter((a) => !a.moving);
  const selected = result.accounts.find((a) => a.account.id === picked) ?? moving[0] ?? staying[0];
  const n = (v: Verdict) => moving.filter((a) => a.verdict === v).length;
  const replayed = moving.reduce((sum, a) => sum + a.worked, 0);
  const update: Update = (change) => setW(change);
  const restart = (next: Workspace, note = "") => { setW(next); setSaid(note); setPicked(null); setPolicyId(null); setVersion((v) => v + 1); };
  const openLoader = () => { setLoading(true); requestAnimationFrame(() => document.getElementById("load")?.scrollIntoView({ behavior: "smooth" })); };
  const openPolicy = (id: string) => { setPolicyId(id); requestAnimationFrame(() => document.getElementById("policy")?.scrollIntoView({ behavior: "smooth" })); };
  const pick = (id: string) => { setPicked(id); if (window.innerWidth <= 1000 || loading) requestAnimationFrame(() => document.getElementById("detail")?.scrollIntoView({ behavior: "smooth" })); };

  const parts = [
    n("go") && `${n("go")} may move`, n("stop") && `${n("stop")} would break something`,
    n("unknown") && `${n("unknown")} cannot be judged yet`, n("held") && `${n("held")} held back`,
  ].filter(Boolean).join(", ");

  return (
    <main>
      <header>
        <div>
          <p className="name">Landing zone move rehearsal</p>
          <h1>{moving.length ? `${count(moving.length, "account changes", "accounts change")} OU: ${parts}.` : "No account is set to move. Pick one and give it a destination."}</h1>
          <p className="lead">
            For the architect who moves accounts into a landing zone. A move swaps the service control policies an account inherits from its OU. This page
            replays {replayed.toLocaleString("en-US")} CloudTrail calls against the policies of the target OU and names what would stop, before anyone runs <code>move-account</code>.
          </p>
          {n("stop") + n("unknown") > 0 && <p className="start"><strong>Start here:</strong> pick an account below, read what would stop, and settle it there. Then press <a href="#plan">Write the change plan</a>.</p>}
        </div>
        <div className="tools">
          <label>Move date <DayInput value={w.date.slice(0, 10)} set={(d) => update((x) => ({ ...x, date: `${d}T12:00:00Z` }))} /></label>
          <button className="quiet" onClick={() => (loading ? setLoading(false) : openLoader())}>{loading ? "Close the loader" : "Load your own"}</button>
          <button className="quiet" onClick={() => { restart(sampleWorkspace(new Date().toISOString())); setLoading(false); }}>Reset sample data</button>
        </div>
      </header>

      {loading && <Load key={version} w={w} update={update} restart={restart} said={said} show={pick} />}

      <div className="work">
        <nav aria-label="Accounts">
          <h2>This wave</h2>
          {moving.length ? <ul>{moving.map((a) => <Row key={a.account.id} a={a} w={w} on={a === selected} pick={() => pick(a.account.id)} />)}</ul> : <p>Empty.</p>}
          <details open={!moving.length || staying.some((a) => a.verdict !== "stays")}>
            <summary>{count(staying.length, "account stays", "accounts stay")} in place</summary>
            <ul>{staying.map((a) => <Row key={a.account.id} a={a} w={w} on={a === selected} pick={() => pick(a.account.id)} />)}</ul>
          </details>
        </nav>
        <Detail key={selected.account.id + version} a={selected} w={w} org={result.org} update={update} openPolicy={openPolicy} openLoader={openLoader} />
      </div>

      {policyId && <PolicyEditor key={`${policyId}${version}`} id={policyId} w={w} org={result.org} accounts={result.accounts} update={update} close={() => setPolicyId(null)} />}
      <PlanView key={`plan${version}`} w={w} update={update} />
      <footer>The sample organization, its accounts and its logs are invented. Everything runs in this browser tab: what you paste is not sent anywhere, and a reload clears it.</footer>
    </main>
  );
}
