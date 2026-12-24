import { useEffect, useRef, useState } from "react";
import { Ask } from "./Ask";
import { Own } from "./Own";
import { call, cell, last, LETTER, LEVEL, rows, type Blocker, type Decision, type Folder, type Pick, type Report, type Setup, type Why } from "./model";

const KEY = "share-move-access-check/1";
type Tab = "check" | "own";
const TABS: { id: Tab; label: string }[] = [{ id: "check", label: "Access check" }, { id: "own", label: "Your own share" }];

const tabNow = (): Tab => (window.location.hash === "#own" ? "own" : "check");

function load(): Setup | null {
  try {
    const s = JSON.parse(localStorage.getItem(KEY) ?? "null") as Setup | null;
    return s && typeof s.inputs?.icacls === "string" && s.decisions ? s : null;
  } catch { return null; }
}

export function App() {
  const [setup, setSetup] = useState<Setup | null>(load);
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState("");
  const [tab, setTab] = useState<Tab>(tabNow);
  const [picked, setPicked] = useState<Pick | null>(null);
  const [again, setAgain] = useState(0);
  const [busy, setBusy] = useState(true);
  const [sample, setSample] = useState(false);
  const [form, setForm] = useState(0);

  // The tab is in the address, so Back returns to the tab before it.
  useEffect(() => {
    const move = () => { setTab(tabNow()); window.scrollTo(0, 0); };
    window.addEventListener("hashchange", move);
    return () => window.removeEventListener("hashchange", move);
  }, []);
  const go = (t: Tab) => { window.location.hash = t === "own" ? "own" : "check"; };

  useEffect(() => {
    const stop = new AbortController();
    const failed = (e: Error) => { if (!stop.signal.aborted) { setError(e.message); setBusy(false); } };
    setBusy(true);
    if (!setup) {
      call<Setup["inputs"]>("sample", undefined, stop.signal).then((inputs) => setSetup({ inputs, mode: "copy", decisions: {} })).catch(failed);
    } else {
      try { localStorage.setItem(KEY, JSON.stringify(setup)); } catch { /* a private window or a large share: the page still works */ }
      call<Report>("check", setup, stop.signal).then((r) => {
        setReport(r); setError(""); setBusy(false); setSample(setup.inputs.icacls.includes("Survey Team Closure"));
        setPicked((p) => p && r.folders.some((f) => f.path === p.folder) && r.people.some((x) => x.login === p.login) ? p : null);
      }).catch(failed);
    }
    return () => stop.abort();
  }, [setup, again]);

  const reset = () => { try { localStorage.removeItem(KEY); } catch { /* nothing was kept */ } setPicked(null); go("check"); setReport(null); setSetup(null); setForm(form + 1); setAgain(again + 1); };
  const decide = (folder: string, d: Decision | null) => setSetup((s) => {
    if (!s) return s;
    const decisions = { ...s.decisions };
    if (d) decisions[folder] = d; else delete decisions[folder];
    return { ...s, decisions };
  });
  const firstHit = report?.blockers.find((b) => "person" in b) as { folder: string; person: string } | undefined;
  const pick: Pick | null = picked ?? (firstHit ? { folder: firstHit.folder, login: firstHit.person } : null)
    ?? (report ? { folder: report.folders[0].path, login: report.people[0].login } : null);
  const plan = () => { setPicked(pick); setSetup((s) => s && { ...s, mode: "groups" }); };
  const show = (p: Pick, move: boolean) => {
    setPicked(p);
    if (move || window.innerWidth < 1000) requestAnimationFrame(() => document.getElementById("why")?.scrollIntoView({ behavior: "smooth", block: window.innerWidth < 1000 ? "start" : "nearest" }));
  };

  return (
    <>
      <header>
        <div><h1>Share move access check</h1><p>For the team that moves a Windows file server to SharePoint. See who would gain or lose access before a wave of folders moves, and fix it.</p></div>
        <nav aria-label="Views">
          {TABS.map(({ id, label }) => <button key={id} aria-current={tab === id ? "page" : undefined} onClick={() => go(id)}>{label}</button>)}
          <button className="reset" onClick={reset}>Reset sample data</button>
        </nav>
      </header>
      <main>
        {error && <p className="error" role="alert">{error} <button onClick={() => setAgain(again + 1)}>Try again</button></p>}
        {setup && <div hidden={tab !== "own"}><Own key={form} inputs={setup.inputs} onUse={(inputs) => { setPicked(null); setReport(null); setSetup({ inputs, mode: "copy", decisions: {} }); setForm(form + 1); go("check"); }} /></div>}
        {tab === "check" && !report && !error && <p className="wait">Reading the permissions...</p>}
        {tab === "check" && report && setup && pick && (
          <div aria-busy={busy} className={busy ? "busy" : ""}>
            <Verdict r={report} onPlan={plan} onMode={(mode) => { setPicked(pick); setSetup({ ...setup, mode }); }} />
            <Matrix r={report} pick={pick} onPick={(p) => show(p, false)} />
            <div className="two">
              <Findings r={report} pick={pick} decisions={setup.decisions} onSee={(p) => show(p, true)} onDecide={decide} />
              <div>
                <Reason setup={setup} pick={pick} report={report} again={again} />
                <Ask setup={setup} pick={pick} report={report} sample={sample} />
              </div>
            </div>
            <Plan r={report} setup={setup} />
          </div>
        )}
      </main>
      <footer>The office, its people and its files are invented. What you paste is sent to be checked, is not kept on the server, and stays in this browser until you reset.</footer>
    </>
  );
}

function Verdict({ r, onPlan, onMode }: { r: Report; onPlan: () => void; onMode: (m: Setup["mode"]) => void }) {
  const open = r.blockers.filter((b) => b.kind !== "more" && b.kind !== "less").length;
  const people = (n: number) => `${n} of ${r.total} people`;
  const moved = r.blockers.some((b) => b.kind === "more" || b.kind === "less");
  const says = [
    r.opened > 0 && `${people(r.opened)} could open files that are closed to them today.`,
    r.lost > 0 && `${r.lost} ${r.lost === 1 ? "person" : "people"} would lose access they have today.`,
    !r.opened && !r.lost && moved && "Some people would get another right than today.",
    r.mode === "groups" && !moved && open > 0 && "Nobody on the people list gains or loses access by accident.",
    !moved && open > 0 && `${open} ${open === 1 ? "question is" : "questions are"} left under "What stops it".`,
    r.go && `Everybody on the people list keeps today's access${r.folders.some((f) => f.today !== f.target) ? ", except where the owner closed a folder" : ""}.`,
  ].filter(Boolean);
  return (
    <section className={`verdict ${r.go ? "go" : "hold"}`}>
      <div><h2>{r.go ? "This wave can move." : "Hold this wave."}</h2><p>{says.join(" ")}</p>
        {r.mode === "copy" && moved && <div className="guide"><button className="main" onClick={onPlan}>Plan the groups</button><p>SharePoint has no deny entry and no limit on the share. Groups can give today's access without them.</p></div>}
      </div>
      <div className="modes" role="group" aria-label="How permissions reach SharePoint">
        <button aria-pressed={r.mode === "copy"} onClick={() => onMode("copy")}>Copy the permissions</button>
        <button aria-pressed={r.mode === "groups"} onClick={() => onMode("groups")}>Use planned groups</button>
      </div>
    </section>
  );
}

function Matrix({ r, pick, onPick }: { r: Report; pick: Pick; onPick: (p: Pick) => void }) {
  const shown = rows(r.folders);
  return (
    <section className="sheet">
      <div className="scroll"><table className="matrix">
        <caption>Who can open what after the move{r.mode === "copy" ? ", if the permissions are copied as they are" : ", with the planned groups"}. Choose a cell to see why.</caption>
        <thead><tr><th scope="col">Folder</th>{r.people.map((p) => <th scope="col" key={p.login} title={p.role}><span>{p.name}</span></th>)}</tr></thead>
        <tbody>{shown.map((f) => <Row key={f.path} f={f} r={r} pick={pick} onPick={onPick} />)}</tbody>
      </table></div>
      <p className="legend">
        <span><i className="more">R</i>gets more than today</span><span><i className="less">C</i>loses access</span><span><i className="closed" />closed by the owner</span>
        <span><i className="same">R</i>as today</span><span>R read, C contribute, F full control</span>
      </p>
      {(shown.length < r.folders.length || r.people.length < r.total) && <p className="note">Shown: {shown.length} of {r.folders.length} folders with permissions of their own and {r.people.length} of {r.total} people, those with changes first. The counts above cover all of them.</p>}
    </section>
  );
}

function Row({ f, r, pick, onPick }: { f: Folder; r: Report; pick: Pick; onPick: (p: Pick) => void }) {
  return (
    <tr>
      <th scope="row" title={f.path} style={{ paddingLeft: 10 + Math.min(f.depth, 4) * 16 }}><span>{last(f.path)}</span>{f.labels.some((l) => /confidential$/i.test(l)) && <small>Confidential</small>}</th>
      {r.people.map((p, i) => {
        const c = cell(f, i), on = pick.folder === f.path && pick.login === p.login;
        const text = c.kind === "less" ? LETTER[c.now] : LETTER[c.then];
        return <td key={p.login}><button className={`${c.kind}${c.then || c.now ? "" : " none"}${on ? " on" : ""}`} aria-pressed={on}
          aria-label={`${p.name}, ${last(f.path)}: today ${LEVEL[c.now]}, after the move ${LEVEL[c.then]}`} onClick={() => onPick({ folder: f.path, login: p.login })}>{text}</button></td>;
      })}
    </tr>
  );
}

function say(b: Blocker): string {
  const folder = last(b.folder);
  if (b.kind === "more") return b.opened ? `${b.opened} ${b.opened === 1 ? "person" : "people"} could open ${folder}, which is closed to them today.` : `${b.people} ${b.people === 1 ? "person" : "people"} could change files in ${folder}. Today they can only read them.`;
  if (b.kind === "less") return `${b.people} ${b.people === 1 ? "person" : "people"} would lose access they have today to ${folder}.`;
  if (b.kind === "decide") return `${folder} holds a confidential file (${b.files[0]}) and is open to ${b.people} people today. Keeping it so means an assistant can quote it to any of them.`;
  if (b.kind === "unknown") return `${b.who} has a right on ${folder}, but it is not in groups or people. Add it, or nobody knows who loses access.`;
  if (b.kind === "member") return `${b.who} is in ${b.group}, which has a right on ${folder}, but is not on the people list. Add it there. Set active to no if nobody may use it.`;
  return `The file ${folder} has access of its own. Move it to a folder of its own on the share, then check again.`;
}

function Findings({ r, pick, decisions, onSee, onDecide }: { r: Report; pick: Pick; decisions: Setup["decisions"]; onSee: (p: Pick) => void; onDecide: (f: string, d: Decision | null) => void}) {
  const decided = r.folders.filter((f) => f.wide && decisions[f.path]);
  return (
    <section className="findings"><h2>{r.go ? "Settled" : "What stops it"}</h2>
      {r.go && <p>{r.mode === "groups" ? "Nothing is left to settle. Take the script at the bottom of the page." : "A plain copy keeps today's access. No script is needed."}</p>}
      <ol>{r.blockers.slice(0, 30).map((b, i) => (
        <li key={i} className={`${b.kind}${b.folder === pick.folder ? " here" : ""}`}><p>{say(b)}</p>
          {"person" in b && <button aria-label={`See one person: ${last(b.folder)}`} onClick={() => onSee({ folder: b.folder, login: b.person })}>See one person</button>}
          {b.kind === "decide" && <div className="row">
            {b.editors > 0 && <button className="main" onClick={() => onDecide(b.folder, "limit")}>Only people who can change it ({b.editors})</button>}
            <button onClick={() => onDecide(b.folder, "keep")}>Keep it open to all</button>
          </div>}
        </li>
      ))}</ol>
      {r.blockers.length > 30 && <p className="note">And {r.blockers.length - 30} more.</p>}
      {decided.map((f) => <p className="decided" key={f.path}><b>{last(f.path)}:</b> the owner {decisions[f.path] === "limit" ? `keeps only the ${f.editors} people who can change it` : "keeps it open to all"}. <button onClick={() => onDecide(f.path, null)}>Undo</button></p>)}
      {r.notes.length > 0 && <details><summary>Left out of the check ({r.notes.length})</summary><ul>{r.notes.map((n) => <li key={n}>{n}</li>)}</ul></details>}
    </section>
  );
}

function Reason({ setup, pick, report, again }: { setup: Setup; pick: Pick; report: Report; again: number }) {
  const [why, setWhy] = useState<Why | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    const stop = new AbortController();
    call<Why>("explain", { ...setup, ...pick }, stop.signal).then((w) => { setWhy(w); setError(""); }).catch((e: Error) => { if (!stop.signal.aborted) setError(e.message); });
    return () => stop.abort();
  }, [setup, pick.folder, pick.login, again]);
  const f = report.folders.find((x) => x.path === pick.folder), i = report.people.findIndex((p) => p.login === pick.login);
  if (!f || i < 0) return null;
  const c = cell(f, i), ready = why && why.folder === pick.folder && why.login === pick.login;
  return (
    <section id="why" className="why"><h2>{report.people[i].name} and {last(f.path)}</h2>
      {error && <p className="error" role="alert">{error}</p>}
      <div className="steps">
        <div><small>Today on the file server</small><b>{LEVEL[c.now]}</b>{ready && why.today.map((t) => <p key={t}>{t}</p>)}</div>
        <div className={c.kind}><small>After the move</small><b>{LEVEL[c.then]}</b>{ready && why.after.map((t) => <p key={t}>{t}</p>)}</div>
      </div>
    </section>
  );
}

function Plan({ r, setup }: { r: Report; setup: Setup }) {
  const [text, setText] = useState("");
  const [error, setError] = useState("");
  const link = useRef<HTMLAnchorElement>(null);
  useEffect(() => { setText(""); setError(""); }, [setup]);
  const make = async (save: boolean) => {
    try {
      const { text } = await call<{ text: string }>("script", setup);
      setText(text); setError("");
      if (save && link.current) {
        const url = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
        link.current.href = url; link.current.click();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
      }
    } catch (e) { setError((e as Error).message); }
  };
  const unique = r.folders.filter((f) => f.unique).slice(0, 100);
  return (
    <section className="plan"><h2>{r.mode === "copy" ? "Permissions a copy would set" : "Permissions the script will set"}</h2>
      <div className="scroll"><table>
        <thead><tr><th>Folder</th><th>Contribute or more</th><th>Read</th></tr></thead>
        <tbody>{unique.map((f) => <tr key={f.path}><td>{f.path}</td>{[false, true].map((read) => <td key={String(read)} data-label={read ? "Read" : "Contribute or more"}>{f.grants.filter((g) => (g.level === "Read") === read).map((g, i) => (
          <span key={i} className={g.new ? "new" : ""}>{g.who}{g.level === "Full Control" ? " (full)" : ""} <small>{g.people}{g.new ? ", new group" : ""}</small></span>))}</td>)}</tr>)}</tbody>
      </table></div>
      <p className="note">{r.folders.length - r.folders.filter((f) => f.unique).length > 0 ? "Folders not listed take their permissions from the folder above. " : ""}The number is how many people a group holds.</p>
      {r.go && r.mode === "groups" ? <div className="row"><button className="main" onClick={() => make(true)}>Download the script</button><button onClick={() => (text ? setText("") : make(false))}>{text ? "Hide the script" : "Read the script"}</button></div>
        : <p className="note">{r.go ? "No script is needed for a plain copy. Choose \"Use planned groups\" if you want one." : "The PowerShell script can be taken with the planned groups, once nothing stops the wave."}</p>}
      <a ref={link} download="set-wave-permissions.ps1" hidden>script</a>
      {error && <p className="error" role="alert">{error}</p>}
      {text && <pre tabIndex={0}>{text}</pre>}
    </section>
  );
}
