import { useMemo, useRef, useState } from "react";
import { packZip, readPackage, readZip, type Files, type Package } from "./core/package";
import { fileName, plan, readSettings, runbook, settingsFile } from "./core/plan";
import { notCompared, rehearse, settleCarried, suggest, type Action, type Decision, type Finding, type Input, type Result, type Settings } from "./core/rehearse";
import { SAMPLE } from "./core/sample";
import { failure, headline, namesOf, permissions, place } from "./core/words";
import { Detail } from "./Detail";

type Loaded = { files: Files; pkg: Package };
type Slot = "release" | "installed" | "snapshot";
type State = {
  sample: boolean; release: Loaded | null; installed: Loaded | null; snapshot: Loaded | null; others: Loaded[];
  settings: Settings | null; counts: Record<string, number>; action: Action; overwrite: boolean; decisions: Record<string, Decision>; present: string[];
};
const load = (files: Files): Loaded => ({ files, pkg: readPackage(files) });
const start = (): State => ({
  sample: true, release: load(SAMPLE.release), installed: load(SAMPLE.installed), snapshot: load(SAMPLE.snapshot), others: [],
  settings: readSettings(SAMPLE.settings), counts: SAMPLE.counts, action: "upgrade", overwrite: false, decisions: {}, present: [],
});
const inputOf = (s: State): Input | null => s.release && { ...s, release: s.release.pkg, installed: s.installed?.pkg ?? null, snapshot: s.snapshot?.pkg ?? null, others: s.others.map((o) => o.pkg) };

function save(name: string, data: BlobPart, type: string) {
  const url = URL.createObjectURL(new Blob([data], { type }));
  const a = Object.assign(document.createElement("a"), { href: url, download: name });
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}

const ACTIONS: [Action, string][] = [["upgrade", "Upgrade"], ["stage", "Stage for upgrade"], ["update", "Update"]];
const SLOTS: [Slot, string, string][] = [
  ["release", "New release", "The managed zip you want to import"],
  ["installed", "Installed in production", "The managed zip of the version production has, from your build archive"],
  ["snapshot", "Production snapshot", "An unmanaged solution exported from production that holds only the components with an unmanaged layer"],
];
const plural = (n: number, one: string, many = `${one}s`) => `${n.toLocaleString("en-US")} ${n === 1 ? one : many}`;

function tally(open: Finding[]): string[] {
  const n = (k: Finding["kind"], kind?: string) => open.filter((f) => f.kind === k && (!kind || f.component.kind === kind));
  const rows = (k: Finding["kind"]) => n(k).some((f) => f.rows === undefined) ? null : n(k).reduce((a, f) => a + (f.rows ?? 0), 0);
  const out: string[] = [];
  const hidden = n("hidden").filter((f) => f.hidden.length).length + n("above").length, dropped = n("hidden").filter((f) => !f.hidden.length).length;
  if (hidden) out.push(`${plural(hidden, "component")} where users keep seeing the old version`);
  if (dropped) out.push(`${plural(dropped, "component")} where production's own change is dropped`);
  const roles = n("privileges").map(permissions), taken = roles.reduce((a, r) => a + r.taken, 0), back = roles.reduce((a, r) => a + r.back, 0);
  if (taken) out.push(`${plural(taken, "permission")} taken away`);
  if (back) out.push(`${plural(back, "permission")} that production took away given back`);
  if (n("clash").length) out.push(rows("clash") === null ? "an option value with two meanings" : `${plural(rows("clash")!, "row")} with an option value that means two things`);
  if (n("options").length) out.push(`${plural(n("options").length, "choice column")} losing an option`);
  if (n("delete").length) out.push(rows("delete") === null ? "data deleted, amount unknown" : `the values of ${plural(rows("delete")!, "row")} deleted`);
  if (n("setting").length) out.push(`${plural(n("setting").length, "setting")} without a usable value`);
  return out;
}

const toPart = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });

function Verdict({ input, result, onPresent }: { input: Input; result: Result; onPresent: (solution: string) => void }) {
  const by = (s: Finding["status"]) => result.findings.filter((f) => f.status === s);
  if (result.outcome === "fails") return <section className="verdict fails" aria-live="polite"><h2>{failure(result, input.action)}</h2>
    <ul>{result.blockers.map((b) => <li key={b.text}><b>{b.text}</b> {b.fix} {b.solution && <button onClick={() => onPresent(b.solution!)}>Production has {b.solution}</button>}</li>)}</ul></section>;
  const settingsOnly = by("open").length > 0 && by("open").every((f) => f.kind === "setting");
  if (result.outcome === "unsafe" && settingsOnly) return <section className="verdict rebuild" aria-live="polite"><h2>{plural(by("open").length, "setting")} still {by("open").length === 1 ? "needs" : "need"} a value</h2>
    <p>{by("open").map((f) => f.component.name).join(", ")}. The other findings are settled.</p><p><button className="primary" onClick={() => toPart("detail")}>Fill it in</button></p></section>;
  if (result.outcome === "unsafe") return <section className="verdict unsafe" aria-live="polite"><h2>The import would go in, and production would still be wrong</h2>
    <ul>{tally(by("open")).map((t) => <li key={t}>{t}</li>)}</ul></section>;
  if (result.outcome === "rebuild") return <section className="verdict rebuild" aria-live="polite"><h2>Do not import this package yet</h2>
    <p>{plural(by("rebuild").length, "component")} in production {by("rebuild").length === 1 ? "has a change" : "have changes"} that you chose to keep. They belong in the next build.</p><p><button onClick={() => toPart("plan")}>Go to the next build</button></p></section>;
  const open = notCompared(input);
  const differs = [...input.release.components.values()].filter((c) => JSON.stringify(Object.entries(result.after.get(c.key) ?? {}).sort()) !== JSON.stringify(Object.entries(c.facts).sort())).length;
  return <section className="verdict ready" aria-live="polite"><h2>{differs ? "Ready for production, with differences you know about" : open.length ? "Ready, apart from what is not compared" : "Ready: production will match what you tested"}</h2>
    <p>{differs ? `${plural(differs, "component")} of the release will look different in production.` : `All ${input.release.components.size} components read from the release will show in production as they are in the package${input.installed && !input.snapshot ? ", unless someone changed them there" : ""}.`} Follow the release plan in its order.</p>
    {open.length > 0 && <p><b>Not compared, check by hand:</b> {open.join(", ")}.</p>}<p><button onClick={() => toPart("plan")}>Go to the release plan</button></p></section>;
}

export function App() {
  const [state, setState] = useState<State>(start);
  const [picked, setPicked] = useState<string | null>(null);
  const [error, setError] = useState(""), [note, setNote] = useState("");
  const [editing, setEditing] = useState<{ slot: Slot; text: string } | null>(null);
  const page = useRef<HTMLElement>(null);
  const input = useMemo(() => inputOf(state), [state]);
  const result = useMemo(() => input && rehearse(input), [input]);
  const names = useMemo(() => namesOf(input?.release, input?.snapshot, input?.installed), [input]);
  const steps = input && result ? plan(input, result) : [];

  const rank = { open: 0, rebuild: 1, planned: 2, note: 3 } as const;
  const kinds = ["form", "view", "flow", "process", "role", "choice", "column", "table", "variable", "connection"];
  const findings = [...(result?.findings ?? [])].sort((a, b) => rank[a.status] - rank[b.status] || kinds.indexOf(a.component.kind) - kinds.indexOf(b.component.kind));
  const current = findings.find((f) => f.key === picked) ?? findings[0];
  const patch = (p: Partial<State>) => { setNote(""); setError(""); setState((s) => ({ ...s, ...p })); };
  const pick = (key: string) => {
    setPicked(key);
    if (window.matchMedia("(max-width: 900px)").matches) setTimeout(() => document.getElementById("detail")?.scrollIntoView({ behavior: "smooth", block: "start" }), 0);
  };

  function put(slot: Slot | "others", loaded: Loaded) {
    setError(""); setNote(""); setEditing(null);
    setState((s) => {
      // The first file of another solution replaces the sample as a whole, so invented data never mixes with real data.
      const own = s.sample && !["MemberGrants", "ProductionSnapshot", "GrantReporting"].includes(loaded.pkg.uniqueName);
      const from: State = own ? { ...s, sample: false, release: null, installed: null, snapshot: null, others: [], settings: null, counts: {}, decisions: {}, present: [] } : s;
      const next: State = slot === "others"
        ? { ...from, others: [...from.others.filter((o) => o.pkg.uniqueName !== loaded.pkg.uniqueName), loaded] }
        : { ...from, [slot]: loaded };
      const nextInput = inputOf(next);
      return nextInput ? { ...next, decisions: settleCarried(nextInput) } : next;
    });
  }
  async function open(slot: Slot | "others" | "settings", file?: File) {
    if (!file) return;
    try {
      if (file.size > 40 * 1024 * 1024) throw new Error("The file is larger than 40 MB, more than this page opens.");
      if (slot === "settings") patch({ settings: readSettings(await file.text()) });
      else {
        const loaded = load(readZip(new Uint8Array(await file.arrayBuffer())));
        if (slot === "snapshot" && loaded.pkg.managed) throw new Error("This is a managed export. The snapshot has to be an unmanaged one from production.");
        if ((slot === "installed" || slot === "others") && !loaded.pkg.managed) throw new Error("This is an unmanaged export. Open the managed zip that was imported into production.");
        put(slot, loaded);
      }
      setNote(`${file.name} is open. It stays in this browser.`);
    } catch (e) { setNote(""); setError(`${file.name}: ${(e as Error).message}`); }
  }
  function applyEdit() {
    if (!editing) return;
    const was = state[editing.slot]!;
    const path = Object.keys(was.files).find((n) => /customizations\.xml$/i.test(n))!;
    try { put(editing.slot, load({ ...was.files, [path]: editing.text })); setNote("The edit is applied and the import rehearsed again."); }
    catch (e) { setNote(""); setError((e as Error).message); }
  }

  const reporting = state.others.some((o) => o.pkg.uniqueName === "GrantReporting");
  const picker = (slot: Slot | "others" | "settings", label: string) => <label className="file">{label}
    <input type="file" accept={slot === "settings" ? ".json,application/json" : ".zip,application/zip"} onChange={(e) => { void open(slot, e.target.files?.[0]); e.target.value = ""; }} /></label>;

  return <main ref={page}>
    <header>
      <div><p className="app">Solution import rehearsal</p>
        <h1>Will production look like what you tested?</h1>
        <p>For developers who move Dynamics 365 and Dataverse solutions from Test to production. This page reads the solution files, applies the layering rules, and shows what users will see after the import.</p></div>
      <button onClick={() => { setState(start()); setPicked(null); setError(""); setNote("The sample is back as it was."); setEditing(null); }}>{state.sample ? "Reset sample data" : "Back to the sample"}</button>
    </header>

    {error && <p className="error" role="alert"><span>{error}</span><button className="link" onClick={() => setError("")}>Close</button></p>}
    {note && <p className="done" role="status"><span>{note}</span><button className="link" onClick={() => setNote("")}>Close</button></p>}

    {!input || !result ? <section className="verdict rebuild"><h2>Open the new release</h2><p>The sample is gone because you opened a file of your own. Add the managed zip you want to import. {picker("release", "Open new release")}</p></section> : <>
      <section className="setup">
        {state.sample && <p className="kind">Sample release. The solution, its row counts and its addresses are invented.</p>}
        <div className="route"><b>{input.release.label} {input.release.version}</b><span>into production, which has {input.installed ? <b>{input.installed.version}</b> : "no earlier version"}{input.snapshot && <> and unmanaged layers on <b>{plural([...input.snapshot.components.values()].filter((c) => !["choice", "connection", "variable"].includes(c.kind)).length, "component")}</b></>}</span></div>
        <div className="choices">
          <div role="group" aria-label="Solution action"><span>Solution action</span>{ACTIONS.map(([a, l]) => <button key={a} disabled={!input.installed && a !== "upgrade"} aria-pressed={state.action === a} onClick={() => patch({ action: a })}>{l}</button>)}</div>
          <label className="check"><input type="checkbox" checked={state.overwrite} onChange={(e) => patch({ overwrite: e.target.checked })} />Overwrite customizations</label>
          {state.sample && <label className="check"><input type="checkbox" checked={reporting} onChange={(e) => patch({ others: e.target.checked ? [...state.others, load(SAMPLE.reporting)] : state.others.filter((o) => o.pkg.uniqueName !== "GrantReporting") })} />Grant Reporting 1.4 is installed too</label>}
        </div>
      </section>

      <Verdict input={input} result={result} onPresent={(solution) => patch({ present: [...state.present.filter((x) => x !== solution), solution] })} />
      {result.outcome === "unsafe" && findings.some((f) => f.status === "open" && (f.options.length || f.kind === "delete")) &&
        <p className="act"><button className="primary" onClick={() => {
          const next = suggest(input), findings = rehearse({ ...input, ...next }).findings, count = (s: Finding["status"]) => findings.filter((f) => f.status === s).length;
          setPicked(null); patch(next); setNote(`Chosen: ${plural(count("rebuild"), "finding")} for the next build, ${count("planned")} for the release plan, ${count("open")} still open.`);
        }}>Choose what loses nothing</button> Keeps production's own changes by moving them into the next build, removes layers that hold nothing, and copies data before it is deleted.</p>}

      {findings.length > 0 && current && <section className="work">
        <nav aria-label="Findings">{findings.map((f) => <button key={f.key} aria-current={f.key === current.key} className={f.status} onClick={() => pick(f.key)}>
          <span className="kind">{place(f.component, names)}</span><b>{f.component.name}</b><span>{headline(f)}</span>
          <em>{{ open: "Open", rebuild: "Next build", planned: "In the plan", note: "For your information" }[f.status]}</em></button>)}</nav>
        <Detail key={current.key} finding={current} input={input} result={result} names={names}
          onDecide={(d) => { const decisions = { ...state.decisions }; if (d) decisions[current.key] = d; else delete decisions[current.key]; setPicked(current.key); patch({ decisions }); }}
          onCount={(k, n) => { const counts = { ...state.counts }; if (n === null) delete counts[k]; else counts[k] = n; setPicked(current.key); patch({ counts }); }}
          onSetting={(name, value) => { setPicked(null); patch({ settings: settingsFile(input.release, input.settings, { [name]: value }) }); window.scrollTo({ top: 0, behavior: "smooth" }); setNote(`${name} is set to ${value} in the deployment settings.`); }} />
      </section>}

      <section className="plan" id="plan"><h2>{result.outcome === "rebuild" ? "Next build" : "Release plan"}</h2>
        {steps.length === 0 ? <p>The plan appears when {result.outcome === "fails" ? "nothing stops the release" : "no finding is open"}. {result.outcome === "unsafe" && `Still open: ${plural(findings.filter((f) => f.status === "open").length, "finding")}.`}</p> : <>
          <ol>{steps.map((s) => <li key={s.id}><h3>{s.title}</h3>{s.lines.length > 0 && <ul>{s.lines.map((l) => <li key={l}>{l}</li>)}</ul>}{s.command && <pre>{s.command}</pre>}
            {s.id === "reload" && state.sample && input.release.version === "2.4.0.0" && <button className="primary" onClick={() => { put("release", load(SAMPLE.rebuilt)); setPicked(null); setNote("Member Grants 2.4.1.0 is open. It contains the changes you kept."); page.current?.scrollIntoView({ behavior: "smooth" }); }}>Open the rebuilt sample 2.4.1.0</button>}</li>)}</ol>
          <p className="row"><button className={result.outcome === "ready" ? "primary" : ""} onClick={() => save("release-plan.md", runbook(input, result), "text/markdown")}>Download plan</button>
            {result.outcome === "ready" && <button onClick={() => save("deployment-settings.json", JSON.stringify(settingsFile(input.release, input.settings, {}), null, 2), "application/json")}>Download deployment settings</button>}</p></>}
      </section>
    </>}

    <section className="files"><h2>Use your own solution</h2>
      <p>Files are read in this browser and not sent. A reload closes them. Row counts are typed in by you, because a solution file has none.</p>
      <div className="slots">{SLOTS.map(([slot, label, hint]) => { const l = state[slot]; return <div key={slot}><h3>{label}</h3><p>{hint}.</p>
        <p className="has">{l ? <><b>{l.pkg.uniqueName} {l.pkg.version}</b>, {l.pkg.managed ? "managed" : "unmanaged"}, {plural(l.pkg.components.size, "component")} read{l.pkg.unread.length > 0 && <>. Not compared: {l.pkg.unread.map((u) => `${u.name} (${u.count})`).join(", ")}</>}</> : "Nothing open"}</p>
        <p className="row">{picker(slot, "Open zip")}{l && <><button onClick={() => save(fileName(l.pkg), new Uint8Array(packZip(l.files)), "application/zip")}>Download</button>
          <button onClick={() => setEditing({ slot, text: Object.entries(l.files).find(([n]) => /customizations\.xml$/i.test(n))![1] })}>Edit XML</button>
          {slot !== "release" && <button onClick={() => patch({ [slot]: null })}>Remove</button>}</>}</p></div>; })}
        <div><h3>Other managed solutions</h3><p>Solutions installed after yours. They can hide your changes or hold on to a column.</p>
          <p className="has">{state.others.length ? state.others.map((o) => `${o.pkg.uniqueName} ${o.pkg.version}`).join(", ") : "None"}{state.present.length > 0 && <>. Confirmed by you: {state.present.join(", ")}</>}</p>
          <p className="row">{picker("others", "Add zip")}{state.others.length + state.present.length > 0 && <button onClick={() => patch({ others: [], present: [] })}>Remove all</button>}</p></div>
        <div><h3>Deployment settings</h3><p>The JSON file with environment variables and connection references for production.</p>
          <p className="has">{state.settings ? `${plural(state.settings.EnvironmentVariables.length, "variable")}, ${plural(state.settings.ConnectionReferences.length, "connection reference")}` : "Nothing open"}</p>
          <p className="row">{picker("settings", "Open JSON")}</p></div>
      </div>
      {editing && <div className="edit"><h3>customizations.xml of {SLOTS.find(([s]) => s === editing.slot)![1].toLowerCase()}</h3>
        <textarea aria-label="customizations.xml" spellCheck={false} value={editing.text} onChange={(e) => setEditing({ ...editing, text: e.target.value })} />
        <p className="row"><button className="primary" onClick={applyEdit}>Apply edit</button><button onClick={() => setEditing(null)}>Close</button></p></div>}
      <details><summary>How to get the three files</summary><pre>{`# New release, from Dev
pac solution export --name MySolution --managed --path MySolution_new_managed.zip

# Production snapshot: in production, create an unmanaged solution, add the existing
# components whose "See solution layers" page shows an unmanaged layer, then
pac solution export --name ProductionSnapshot --path ProductionSnapshot.zip

# Installed version: the managed zip your last release used
pac solution list`}</pre></details>
    </section>

    <section className="rules"><h2>The rules applied</h2><div className="scroll"><table><thead><tr><th>Component</th><th>When production has its own change</th><th>Overwrite customizations</th></tr></thead><tbody>
      <tr><td>Form</td><td>Merged by section. A section changed in production stays on top.</td><td>No effect</td></tr>
      <tr><td>View, column, flow, process</td><td>The top layer wins as a whole.</td><td>Removes production's layer</td></tr>
      <tr><td>Choice options</td><td>Options from all layers are added up. For the same number, the top label shows.</td><td>Removes production's options</td></tr>
      <tr><td>Custom security role</td><td>Replaced by the release.</td><td>No effect, it is replaced anyway</td></tr>
    </tbody></table></div>
      <p>Based on Microsoft's documentation: <a href="https://learn.microsoft.com/en-us/power-platform/alm/solution-layers-alm">solution layers</a>, <a href="https://learn.microsoft.com/en-us/power-platform/alm/how-managed-solutions-merged">how managed solutions are merged</a> and <a href="https://learn.microsoft.com/en-us/power-apps/maker/data-platform/update-solutions">upgrade or update a solution</a>. It does not spell out what happens when two layers use the same option number. That row is this page's reading of the top layer rule.</p></section>
  </main>;
}
