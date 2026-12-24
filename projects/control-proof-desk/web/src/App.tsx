import { useEffect, useRef, useState } from "react";
import { audit, auditLine, brief, briefText, current, evidenceText, headline, newDesk, paper, restore, save, status, takeExport, VERDICTS, type Desk } from "./desk";
import { CONTROLS, CONTROL_IDS, plural, when, type ControlId } from "./engine";
import { Findings } from "./Findings";
import { parseTime, type Texts } from "./records";
import { RecordsView } from "./RecordsView";
import { CopyButton, dateValue, sha256, Tag } from "./parts";
import { SNAPSHOTS } from "./sample";

type State = { desk: Desk; step: number | null };
const KEY = "control-proof-desk-2";
const fresh = (): State => ({ desk: newDesk(SNAPSHOTS[0].texts, parseTime(SNAPSHOTS[0].asOf)!), step: 0 });

function load(): State {
  try {
    const s = JSON.parse(sessionStorage.getItem(KEY) ?? "null");
    if (s) return { desk: restore(s.desk), step: s.step };
  } catch { /* a saved desk from an older version is dropped */ }
  return fresh();
}

const TABS = [["controls", "Controls"], ["brief", "Leadership brief"], ["records", "Records"]] as const;
type Route = { tab: (typeof TABS)[number][0]; control: ControlId | null; key: string | null };
function route(): Route {
  const [tab, control, key] = location.hash.replace(/^#\/?/, "").split("/").map((x) => { try { return decodeURIComponent(x); } catch { return ""; } });
  return { tab: tab === "brief" || tab === "records" ? tab : "controls", control: CONTROL_IDS.includes(control as ControlId) ? (control as ControlId) : null, key: key || null };
}
export const go = (tab: string, control = "", key = "") => { location.hash = `#/${[tab, control, key].map(encodeURIComponent).join("/")}`; };

export function App() {
  const [{ desk, step }, setState] = useState(load);
  const [at, setAt] = useState(route);
  const [news, setNews] = useState("");
  const [draft, setDraft] = useState<Texts>(desk.texts);
  const [hashes, setHashes] = useState<Record<string, string>>({});
  const [unsaved, setUnsaved] = useState(false);
  const pressed = useRef(0);

  useEffect(() => {
    const on = () => setAt(route());
    addEventListener("hashchange", on);
    return () => removeEventListener("hashchange", on);
  }, []);
  useEffect(() => { scrollTo(0, 0); }, [at.tab]);
  useEffect(() => {
    try { sessionStorage.setItem(KEY, JSON.stringify({ desk: save(desk), step })); setUnsaved(false); }
    catch { try { sessionStorage.removeItem(KEY); } catch { /* storage is blocked */ } setUnsaved(true); }
  }, [desk, step]);
  useEffect(() => {
    let on = true;
    sha256(desk.texts).then((h) => { if (on) setHashes(h); });
    return () => { on = false; };
  }, [desk.texts]);

  const set = (d: Desk) => setState((s) => ({ ...s, desk: d }));
  const tell = (d: Desk) => {
    const n = (x: string) => Object.values(d.outcomes).filter((o) => o.kind === x).length;
    const failing = current(d).filter((f) => !f.past).length, causes = current(d).filter((f) => f.past && status(d, f.key).open).length;
    setNews(`Records of ${when(d.asOf)} loaded: ${n("proven")} fixed and proven, ${n("unproven")} not proven, ${failing} still failing, ${plural(causes, "past failure")} to explain.`);
  };
  function show(next: Desk, nextStep: number | null, message?: string) {
    setState({ desk: next, step: nextStep });
    setDraft(next.texts);
    if (message) setNews(message); else tell(next);
    go("controls");
    scrollTo(0, 0);
  }
  function reset() { show(fresh().desk, 0, "The sample is back to Monday, 7 December."); }
  function nextExport() {
    // A double click must not skip Friday.
    if (step === null || Date.now() - pressed.current < 700) return;
    pressed.current = Date.now();
    const s = SNAPSHOTS[step + 1];
    const d = takeExport(desk, s.texts, parseTime(s.asOf)!);
    if (typeof d === "string") setNews(d); else show(d, step + 1);
  }

  const p = paper(desk);
  const upcoming = step === null ? undefined : SNAPSHOTS[step + 1];

  return (
    <>
      <header>
        <div className="wrap bar">
          <strong>Control proof desk</strong>
          <nav>{TABS.map(([id, label]) => <a key={id} href={`#/${id}`} aria-current={at.tab === id ? "page" : undefined}>{label}</a>)}</nav>
          <button className="quiet" onClick={reset}>Reset sample data</button>
        </div>
      </header>
      <main className="wrap">
        {at.tab === "controls" && <>
          <section className="hero">
            <h1>The register calls {p.effective} of {CONTROL_IDS.length} controls effective. <em>The records prove {p.proven}.</em></h1>
            <p>For the person who runs ISO 27001 and ISO 42001 alone. The desk checks each control against exports from HR, your systems and the AI agent log, before the auditor does. {current(desk).length > 0 && <><button className="link" onClick={() => document.getElementById("findings")?.scrollIntoView()}>Decide on the top finding</button>{upcoming ? <>, then press <b>{upcoming.button}</b> to see what was really fixed.</> : "."}</>}</p>
          </section>
          <section className="strip">
            <div><span>Records exported</span><b>{when(desk.asOf)} UTC</b></div>
            <label><span>Audit date</span><input type="date" value={dateValue(desk.audit)} onChange={(e) => { const t = parseTime(e.target.value); if (t !== null) set({ ...desk, audit: t }); }} /></label>
            <label><span>I may accept a risk up to score</span><input type="number" min={0} max={25} value={desk.limit} onChange={(e) => { const limit = Math.max(0, Math.min(25, Math.floor(Number(e.target.value) || 0))); e.target.value = String(limit); set({ ...desk, limit }); }} /></label>
            {upcoming ? <button className="main" onClick={nextExport}>{upcoming.button}</button>
              : <div><span>{step === null ? "These are your own records." : "This is the last sample export."}</span><a href="#/records">Open Records to change them</a></div>}
          </section>
          <p className="news" role="status">{news}</p>
          {unsaved && <p className="error">This browser cannot keep these records. A reload brings the sample back, so copy the brief first.</p>}
          <ControlTable desk={desk} open={at.control} hashes={hashes} />
          <Findings desk={desk} set={set} control={at.control} open={at.key} />
        </>}
        {at.tab === "brief" && <Brief desk={desk} />}
        {at.tab === "records" && <RecordsView desk={desk} draft={draft} setDraft={setDraft} show={show} />}
      </main>
      <footer className="wrap">People, companies and agents are invented. Your records stay in this browser tab: the page has no way to send them, and they are gone when you close the tab.</footer>
    </>
  );
}

function ControlTable({ desk, open, hashes }: { desk: Desk; open: ControlId | null; hashes: Record<string, string> }) {
  const reg = (id: ControlId) => desk.records.register.find((r) => r.v.control === id);
  return (
    <section>
      <div className="scroll">
        <table className="controls">
          <thead><tr><th>Control</th><th>On paper</th><th>In the records</th><th>For the audit</th></tr></thead>
          <tbody>
            {desk.controls.map((c) => {
              const r = reg(c.id), v = VERDICTS[c.verdict];
              const openCount = c.findings.length;
              return (
                <tr key={c.id} className={open === c.id ? "on" : ""}>
                  <td><button className="link" aria-expanded={open === c.id} onClick={() => go("controls", open === c.id ? "" : c.id)}>{CONTROLS[c.id].name}</button><small>{CONTROLS[c.id].ref}</small></td>
                  <td>{r ? (r.v.status === "effective" ? "Effective" : "Not effective") : "Not in the register"}<small>{r?.v.evidence}</small></td>
                  <td><Tag tone={v.tone}>{v.label}</Tag><small>{c.checked}{openCount ? `, ${plural(openCount, "finding")}` : ""}</small></td>
                  <td>{audit(desk, c.id)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {open && <Evidence key={open} desk={desk} id={open} hashes={hashes} />}
    </section>
  );
}

function Evidence({ desk, id, hashes }: { desk: Desk; id: ControlId; hashes: Record<string, string> }) {
  const [shown, setShown] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  // On a phone the panel opens below all six controls, out of sight.
  useEffect(() => { box.current?.scrollIntoView({ block: "nearest" }); }, []);
  const c = desk.controls.find((x) => x.id === id)!, text = evidenceText(desk, id, hashes);
  return (
    <div className="panel" ref={box}>
      <h2>How this control is tested</h2>
      <p>{CONTROLS[id].rule}</p>
      <p>{CONTROLS[id].why}</p>
      {c.notes.length > 0 && <ul>{c.notes.map((n) => <li key={n}>{n}</li>)}</ul>}
      <div className="row"><button onClick={() => setShown(!shown)}>{shown ? "Hide evidence record" : "Show evidence record"}</button>{shown && <CopyButton text={text} label="Copy evidence record" />}</div>
      {shown && <pre>{text}</pre>}
    </div>
  );
}

function Brief({ desk }: { desk: Desk }) {
  const sections = brief(desk);
  const undecided = current(desk).filter((f) => !f.past && !desk.decisions[f.key]).length;
  const forThem = current(desk).some((f) => desk.decisions[f.key]?.type === "escalate");
  return (
    <section className="brief">
      <h1>{headline(desk)}</h1>
      <p>Records of {when(desk.asOf)} UTC. {auditLine(desk)}</p>
      <div className="row"><CopyButton text={briefText(desk)} label="Copy the brief" /><button onClick={() => print()}>Print</button></div>
      {!forThem && <p className="hint">No decision is waiting for leadership{undecided ? `, but ${plural(undecided, "finding")} ${undecided === 1 ? "has" : "have"} no decision yet. Open one under Controls and press Send to leadership or Send to counsel` : ""}.</p>}
      {sections.map((s) => <div key={s.heading}><h2>{s.heading}</h2><ul>{s.lines.map((l) => <li key={l}>{l}</li>)}</ul></div>)}
    </section>
  );
}
