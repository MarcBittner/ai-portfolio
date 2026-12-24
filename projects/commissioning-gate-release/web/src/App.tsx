import { useEffect, useMemo, useState } from "react";
import { Board } from "./Board";
import { GateView } from "./GateView";
import { People } from "./People";
import { compareValues, makePlan, type CertificateValue, type CompareValue, type Plan } from "./plan";
import { sample } from "./sample";
import { load, save } from "./store";
import { check } from "./tables";
import { asReportedTotal, decisionNote, money, plural, verdict } from "./text";
import type { Data } from "./types";
import { YourData, type Draft } from "./YourData";

type Tab = "gates" | "people" | "data";
const TABS: [Tab, string][] = [["gates", "Test gates"], ["people", "People"], ["data", "Your data"]];
/** The address keeps the tab and the gate, so Back, reload and a bookmark work. */
function place(): { tab: Tab; picked: string } {
  const [tab, id = ""] = location.hash.slice(1).split("/");
  if (tab === "people" || tab === "data") return { tab, picked: "" };
  try { return { tab: "gates", picked: decodeURIComponent(id) }; } catch { return { tab: "gates", picked: "" }; }
}
const go = (tab: Tab, id = "") => { location.hash = id ? `${tab}/${encodeURIComponent(id)}` : tab; };
/** Applies a change to the data. Returns the problems when the change cannot be used. */
export type Edit = (label: string, next: Data) => string[];

function differences(before: Plan, after: Plan): string[] {
  const out: string[] = [];
  const name = (p: Plan, id: string) => p.gates.find((g) => g.gate.id === id)?.gate.name.split(",")[0] ?? "no site";
  if (Math.round(before.total) !== Math.round(after.total)) out.push(`The plan now costs ${money(after.total)}, before ${money(before.total)}.`);
  for (const g of after.gates) {
    const old = before.gates.find((x) => x.gate.id === g.gate.id);
    if (old && verdict(old) !== verdict(g)) out.push(`${name(after, g.gate.id)}: ${verdict(g)}, before ${verdict(old)}.`);
  }
  for (const p of after.people) {
    const old = before.people.find((x) => x.person.id === p.person.id);
    if (old && old.at !== p.at) out.push(`${p.person.id}: ${name(after, p.at)}, before ${name(before, old.at)}.`);
  }
  return out;
}

export function App() {
  const [data, setData] = useState(load);
  const [past, setPast] = useState<{ data: Data; label: string }[]>([]);
  const [{ tab, picked }, setPlace] = useState(place);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [kept, setKept] = useState(true);
  const [version, setVersion] = useState(0);
  const [note, setNote] = useState("");
  const [copied, setCopied] = useState<boolean | null>(null);
  const [worth, setWorth] = useState<{ for: Data; compares: CompareValue[]; certificates: CertificateValue[] } | null>(null);

  const plan = useMemo(() => makePlan(data), [data]);
  const last = past.at(-1);
  const changed = useMemo(() => (last ? differences(makePlan(last.data), plan) : []), [last, plan]);
  useEffect(() => {
    const moved = () => setPlace(place());
    addEventListener("hashchange", moved);
    return () => removeEventListener("hashchange", moved);
  }, []);
  useEffect(() => { setKept(save(data)); }, [data]);
  // This prices many plans. In a worker the page stays usable, and a newer change stops the old count.
  useEffect(() => {
    const w = new Worker(new URL("./worker.ts", import.meta.url), { type: "module" });
    w.onmessage = (e: MessageEvent<{ compares: CompareValue[]; certificates: CertificateValue[] }>) => setWorth({ for: data, ...e.data });
    w.postMessage(data);
    return () => w.terminate();
  }, [data]);
  const now = worth?.for === data ? worth : null;

  const edit: Edit = (label, next) => {
    const problems = check(next);
    if (problems.length) return problems;
    setPast((p) => [...p.slice(-19), { data, label }]);
    setData(next);
    setNote("");
    setDraft(null);
    return [];
  };
  const undo = () => { if (!last) return; setData(last.data); setPast(past.slice(0, -1)); setVersion((v) => v + 1); setNote(""); setDraft(null); };
  const reset = () => {
    const next = sample();
    if (JSON.stringify(next) !== JSON.stringify(data)) edit("The sample data is back.", next);
    setDraft(null); setNote(""); setVersion((v) => v + 1);
    go("gates"); scrollTo({ top: 0 });
  };
  const writeNote = async () => {
    const text = decisionNote(data, plan, now?.compares ?? compareValues(data));
    setCopied(null);
    setNote(text);
    try { await navigator.clipboard.writeText(text); setCopied(true); } catch { setCopied(false); }
  };

  const open = (id: string) => {
    go("gates", id);
    setTimeout(() => document.getElementById("gate")?.scrollIntoView({ block: "start" }), 0);
  };
  const gate = plan.gates.find((g) => g.gate.id === picked);
  return (
    <>
      <header className="top">
        <strong>Commissioning Gate Release</strong>
        <nav>
          {TABS.map(([id, text]) => (
            <button key={id} aria-current={tab === id ? "page" : undefined} onClick={() => { go(id); scrollTo({ top: 0 }); }}>{text}</button>
          ))}
        </nav>
        <span className="grow" />
        <button className="quiet" onClick={writeNote}>Copy decision note</button>
        <button className="quiet" onClick={reset}>Reset sample data</button>
      </header>
      <main>
        {!kept && <p className="warn">This browser does not keep data. Your changes are lost when the page closes.</p>}
        {last && (
          <div className="changed" role="status">
            <div><b>{last.label}</b> {changed.length ? changed.join(" ") : "The advice stays the same."}</div>
            <button onClick={undo}>Undo</button>
          </div>
        )}
        {draft && tab !== "data" && (
          <div className="first">
            <div><b>Your tables are not in use yet.</b> This page still shows the plan from before. A change made here drops what you typed.</div>
            <button onClick={() => go("data")}>Back to your tables</button>
          </div>
        )}
        {note && (
          <section className="note">
            <div className="row"><h2>Decision note</h2><small role="status">{copied === null ? "" : copied ? "Copied." : "This browser did not allow copying. Select the text to copy it."}</small><span className="grow" /><button onClick={() => setNote("")}>Close note</button></div>
            <pre>{note}</pre>
          </section>
        )}
        {tab === "gates" && (
          <>
            <div className="ask">
              <h1>{plural(plan.gates.length, "witnessed test")} booked. Which may go ahead?</h1>
              <p>For the engineering lead who releases BMS and EPMS work to testing. <b>Press a gate</b> to see what its percentage hides.</p>
              <p>
                A crew, the owner and the commissioning agent travel for each one. Going ahead on the reported percentages would cost <b>{asReportedTotal(plan)}</b> in standing crews, return visits and late days. The plan below costs <b>{money(plan.total)}</b>, travel included.
              </p>
            </div>
            <Board plan={plan} picked={picked} pick={(id) => (id === picked ? go("gates") : open(id))} />
            {now?.compares.map((c) => (
              <div className="first" key={`${c.gate} ${c.change}`}>
                <div>
                  <b>Ask for one document today.</b> The before/after compare for {c.change} at {plan.gates.find((g) => g.gate.id === c.gate)!.gate.name} can
                  save up to {money(c.saves)}. Without it, every point behind the changed part counts as unproven.
                </div>
                <button onClick={() => open(c.gate)} disabled={picked === c.gate}>Open the gate</button>
              </div>
            ))}
            {gate && <GateView key={`${gate.gate.id} ${version}`} data={data} plan={plan} gate={gate} edit={edit} />}
          </>
        )}
        {tab === "people" && <People data={data} plan={plan} certificates={now?.certificates ?? null} edit={edit} />}
        {tab === "data" && <YourData key={version} data={data} edit={edit} draft={draft} setDraft={setDraft} />}
      </main>
      <footer>All sites, people, costs and readings in the sample are invented. What you enter stays in this browser.</footer>
    </>
  );
}
