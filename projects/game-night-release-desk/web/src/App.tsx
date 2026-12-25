import { type ReactNode, useEffect, useMemo, useRef, useState } from "react";
import { Agent } from "./Agent";
import { Files } from "./Files";
import { type Action, type Decision, type Failure, type FeatureResult, type Input, type Outcome, decide } from "./plan";
import { SAMPLE } from "./sample";

const KEY = "game-night-1";
export const money = (x: number) => "$" + Math.round(x).toLocaleString("en-US");
export const count = (x: number) => Math.round(x).toLocaleString("en-US");
export const many = (n: number, one: string, more = one + "s") => `${count(n)} ${n === 1 ? one : more}`;
const WORD: Record<Action, string> = { ship: "Ship", bridge: "Bridge", hold: "Hold" };
export const KIND = { refused: "Request refused", unreadable: "Answer unreadable", may: "Fails on some answers" };

function kept(): Input {
  try {
    const x = JSON.parse(sessionStorage.getItem(KEY) ?? "null");
    if (x && typeof x.current === "string") return { ...SAMPLE, ...x };
  } catch { /* start with the sample */ }
  return SAMPLE;
}

export function App() {
  const [input, setInput] = useState<Input>(kept);
  const [open, setOpen] = useState<string | null>("Season passes");
  const [files, setFiles] = useState(false);
  const good = useRef<{ d: Decision; input: Input } | null>(null);
  const { d, error } = useMemo(() => {
    try {
      const next = decide(input);
      good.current = { d: next, input };
      return { d: next, error: "" };
    } catch (e) {
      return { d: good.current?.d ?? null, error: e instanceof Error ? e.message : String(e) };
    }
  }, [input]);
  useEffect(() => { if (!error) try { sessionStorage.setItem(KEY, JSON.stringify(input)); } catch { /* works without it */ } }, [input, error]);
  const set = (change: Partial<Input>) => setInput({ ...(error && good.current ? good.current.input : input), ...change });
  const reset = () => { setInput(SAMPLE); setOpen("Season passes"); setFiles(false); };
  const shown = good.current?.input ?? input;

  return <>
    <header><b>Game night release desk</b><span>For the engineering manager of a streaming and ticketing team. Invented data.</span>
      <nav><button onClick={() => setFiles(true)}>Use your own files</button><button onClick={reset}>Reset sample data</button></nav></header>
    <main>
      {error && <p className="error" role="alert">{error} {d && "The answer below is the last good one."}</p>}
      {files && <Files input={shown} close={() => setFiles(false)} use={(x) => { decide(x); setInput(x); setOpen(null); setFiles(false); window.scrollTo(0, 0); }} />}
      {d && <>
        <Top d={d} input={shown} set={set} />
        <Features d={d} input={shown} open={open} setOpen={setOpen} set={set} />
        <Apps d={d} input={shown} set={set} />
        <Later d={d} input={shown} set={set} />
        <Agent d={d} input={shown} sample={shown.current === SAMPLE.current && shown.proposed === SAMPLE.proposed} />
      </>}
      {!d && <button onClick={reset}>Go back to the sample</button>}
    </main>
  </>;
}

export function Num({ value, min, max, step = 1, label, onChange }: { value: number; min: number; max: number; step?: number; label: ReactNode; onChange: (n: number) => void }) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText(String(value)), [value]);
  const n = Number(text), bad = text.trim() === "" || !Number.isFinite(n) || n < min || n > max;
  return <label>{label} <input type="number" className={bad ? "n wrong" : "n"} aria-invalid={bad} min={min} max={max} step={step} value={text}
    onChange={(e) => { setText(e.target.value); const v = Number(e.target.value); if (e.target.value.trim() !== "" && v >= min && v <= max) onChange(v); }}
    onBlur={() => bad && setText(String(value))} />{bad && <span className="small bad"> {min} to {max}</span>}</label>;
}

function Card({ title, o, note, tone, advised }: { title: string; o: Outcome; note: string; tone: string; advised?: boolean }) {
  return <div className={`card ${tone}`}><h2>{title} {advised && <span className="tag green">Advised</span>}</h2>
    <p className="fig">{count(o.people)}</p><p className="soft small">app screens fail for fans on Friday{o.mayPeople > 0 && `, and up to ${count(o.mayPeople)} more, on some answers only`}</p>
    <dl><dt>Refunds and lost sales</dt><dd>{money(o.cost)}</dd><dt>Worth held back, per week</dt><dd>{money(o.heldPerWeek)}</dd></dl><p className="small soft">{note}</p></div>;
}

/** The question in the headline, answered in one or two sentences. */
function answer(d: Decision, input: Input): string {
  const names = (a: Action) => d.features.filter((f) => f.action === a).map((f) => f.name).join(", ");
  const broken = new Set(d.mixed.failing.map((f) => f.app)).size;
  if (d.mixed.failing.length) return Object.keys(input.choices).length ? `No. With your choices ${many(broken, "installed version")} can fail.` : `No. The page found no bridge that works for ${many(broken, "installed version")}. Hold the release.`;
  if (d.blind.length) return `Not known yet. The page cannot judge ${d.blind.join(", ")}. See "Check your files" below.`;
  if (d.over) return `Not in time. The bridges you chose take ${d.hoursUsed} hours and you have ${input.hours}.`;
  if (!d.features.some((f) => f.action !== "ship")) return d.mustUpdate ? "Yes, once the forced updates are out." : "Yes, as it is. No installed version breaks.";
  return `Not as it stands. ${[["Ship", names("ship")], ["Bridge", names("bridge")], ["Hold", names("hold")]].filter((x) => x[1]).map((x) => `${x[0]}: ${x[1]}.`).join(" ")} Then no installed version breaks.`;
}

function Top({ d, input, set }: { d: Decision; input: Input; set: (c: Partial<Input>) => void }) {
  const clean = !d.mixed.failing.length && !d.blind.length, yours = Object.keys(input.choices).length > 0, all = d.breaks.filter((b) => b.breaks.length && d.apps.some((a) => (a.fridays.at(-1) ?? 0) > 0 && b.op.apps.some((x) => x.app === "*" || x.app === a.app)));
  const places = new Set(all.flatMap((b) => b.breaks.map((x) => x.at)));
  const hit = new Set(d.all.failing.map((f) => f.app));
  const n = (a: Action) => d.features.filter((f) => f.action === a).length;
  return <section className="top">
    <div><h1>May this API release go out before Friday's games?</h1>
      <p className="answer" role="status">{answer(d, input)}</p>
      <p>Phones and TVs keep old app versions for months. This page checks the new GraphQL schema against what each installed version asks for, and says what to ship, what to bridge and what to hold. Open a feature below to see the query that would break.</p>
      <div className="row"><Num label="Engineer hours before the freeze" value={input.hours} min={0} max={1000} onChange={(hours) => set({ hours })} />
        <label>Friday's audience <select value={input.audience} onChange={(e) => set({ audience: Number(e.target.value) })}>{[...new Set([1, 1.5, 2, 3, input.audience])].sort((a, b) => a - b).map((x) => <option key={x} value={x}>{x === 1 ? "like last Friday" : `${x} times last Friday`}</option>)}</select></label></div></div>
    <div className="cards">
      <Card title="Ship it all" o={d.all} tone={d.all.failing.length ? "red" : d.blind.length ? "" : "green"} note={d.all.failing.length ? `${many(hit.size, "installed version")} ${[...hit].every((a) => d.all.failing.some((f) => f.app === a && f.certain)) ? (hit.size === 1 ? "breaks" : "break") : "can fail"}.` : d.blind.length ? "Not every installed version could be judged." : "No installed version breaks."} />
      <Card title="Hold it all" o={d.none} tone="" note="Nothing breaks and nothing new goes out." />
      <Card title={yours ? "Your choice" : n("bridge") ? "Ship with bridges" : n("ship") ? "Ship what is safe" : "Nothing can ship yet"} advised={clean && !yours} o={d.mixed} tone={d.mixed.failing.length || d.over ? "red" : clean ? "green" : ""} note={`${n("ship")} shipped as they are, ${n("bridge")} bridged, ${n("hold")} held. ${d.hoursUsed} of ${input.hours} hours.${d.over ? " That is more than you have." : ""}${d.mustUpdate ? ` ${count(d.mustUpdate)} sessions meet an update screen.` : ""}`} />
    </div>
    {places.size > 0 && <p className="say"><b>{d.slipped.length} of {places.size} breaking changes pass query validation.</b> {d.slipped.length > 0 && <>The old queries stay valid, but the installed app gets a value it cannot handle: {d.slipped.join(", ")}.</>}</p>}
    {d.mixed.failing.length > 0 && <Failing rows={d.mixed.failing} />}
    {d.warnings.length > 0 && <div className="say warn"><b>Check your files</b><ul>{d.warnings.map((w) => <li key={w}>{w}</li>)}</ul></div>}
  </section>;
}

export function Failing({ rows }: { rows: Failure[] }) {
  return <div className="scroll"><table className="stack"><thead><tr><th>App</th><th>Screen</th><th>What happens</th><th className="r">Screens hit</th><th className="r">Cost</th></tr></thead><tbody>
    {rows.map((f) => <tr key={f.app + f.operation}><td><b>{f.app}</b></td><td>{f.screen}<br /><span className="small soft">{f.operation}</span></td>
      <td>{f.breaks.map((b) => <div key={b.kind + b.at + b.path}><span className={`tag ${b.kind === "may" ? "amber" : "redtag"}`}>{KIND[b.kind]}</span> <code>{b.at}</code> {b.why}</div>)}</td><td className="r" data-label="Screens hit">{count(f.people)}</td><td className="r" data-label="Cost">{f.certain ? money(f.cost) : "not known"}</td></tr>)}
  </tbody></table></div>;
}

function Features({ d, input, open, setOpen, set }: { d: Decision; input: Input; open: string | null; setOpen: (s: string | null) => void; set: (c: Partial<Input>) => void }) {
  const choose = (name: string, v: string) => {
    const choices = { ...input.choices };
    if (v) choices[name] = v as Action; else delete choices[name];
    set({ choices });
  };
  return <section className="panel"><h2>What goes out</h2><p className="soft small">Ship: as proposed. Bridge: serve the old and the new form together. Hold: not in this release.</p>
    <div className="feats">{d.features.map((f) => <div key={f.name} className={`feat ${open === f.name ? "on" : ""}`}>
      <div className="line"><button className="name" aria-expanded={open === f.name} onClick={() => setOpen(open === f.name ? null : f.name)}>{f.name}</button>
        <span className="small">{money(f.worth)} a week{f.breaks.length > 0 && `, bridge ${f.hours} h`}</span>
        <span className="small">{f.apps.length ? <><b className="bad">{many(f.apps.length, "version")} hit</b> if shipped</> : "no version hit"}</span>
        <span><span className={`tag ${f.action === "hold" ? "grey" : f.action === "bridge" ? "amber" : f.yours && f.breaks.length ? "redtag" : "green"}`}>{WORD[f.action]}</span> <span className="small">{f.reason}</span></span>
        <select aria-label={`Decision for ${f.name}`} value={input.choices[f.name] ?? ""} onChange={(e) => choose(f.name, e.target.value)}><option value="">Let the page decide</option><option value="ship">Ship</option><option value="bridge">Bridge</option><option value="hold">Hold</option></select></div>
      {open === f.name && <Why d={d} f={f} />}</div>)}</div></section>;
}

function Why({ d, f }: { d: Decision; f: FeatureResult }) {
  const mine = new Set(f.breaks);
  const hits = d.breaks.flatMap((x) => x.breaks.filter((b) => mine.has(b.at)).map((b) => ({ ...x, b })));
  if (!hits.length) return <div className="why"><p>No installed app asks for anything this feature changes{f.changes.length ? <>: {f.changes.join(", ")}</> : null}.</p></div>;
  const who = (h: (typeof hits)[number]) => d.live.filter((a) => h.op.apps.some((x) => x.app === "*" || (x.app === a.app && (x.version === "*" || x.version === a.version)))).map((a) => a.id);
  return <div className="why">{hits.map((h) => { const apps = who(h); return apps.length ? <div key={h.op.name + h.b.at + h.b.path} className="hit">
    <div><p><span className={`tag ${h.b.kind === "may" ? "amber" : "redtag"}`}>{KIND[h.b.kind]}</span> <code>{h.b.at}</code> {h.b.why}.</p>
      <p className="small">{h.passesValidation ? <><b>Query validation lets it through:</b> the old query is still valid.</> : "Query validation catches it."}</p>
      <p className="small soft">Sent by {apps.join(", ")}.</p>
      {d.notes[h.b.at] && f.action === "bridge" && <p className="small"><b>Bridge:</b> {d.notes[h.b.at]}.</p>}</div>
    <Source text={h.op.source} path={h.b.path} /></div> : null; })}</div>;
}

/** The query as the app sends it, with the line of the breaking field marked. */
function Source({ text, path }: { text: string; path: string }) {
  const last = path.split(".").at(-1)!.replace("$", "\\$"), lines = text.split("\n");
  const at = lines.findLastIndex((l) => new RegExp(`(^|[^\\w$])${last}([^\\w]|$)`).test(l));
  return <pre tabIndex={0}>{lines.map((l, i) => <span key={i} className={i === at ? "mark" : ""}>{l + "\n"}</span>)}</pre>;
}

function Apps({ d, input, set }: { d: Decision; input: Input; set: (c: Partial<Input>) => void }) {
  const top = Math.max(1, ...d.apps.flatMap((a) => a.fridays));
  return <section className="panel"><h2>Apps in use</h2><p className="soft small">Sessions on the last four Fridays. A forced update takes a version out of the count: its fans meet an update screen first. TVs and gate scanners often cannot be forced.</p>
    <div className="scroll"><table className="stack"><thead><tr><th>Version</th><th>Last four Fridays</th><th className="r">Last Friday</th><th>If all ships</th><th>Force the update</th></tr></thead><tbody>
      {d.apps.map((a) => { const hit = [...new Set(d.all.failing.filter((f) => f.app === a.id).map((f) => f.screen))], last = a.fridays.at(-1)!; const forced = d.forced.includes(a.id);
        return <tr key={a.id}><td><b>{a.id}</b></td><td><span className="bars" aria-hidden="true">{a.fridays.map((n, i) => <i key={i} style={{ height: `${Math.max(3, (n / top) * 30)}px` }} title={count(n)} />)}</span></td><td className="r" data-label="Last Friday">{last ? count(last) : "not in the stores"}</td>
          <td data-label="If all ships">{forced ? <span className="tag grey">update first</span> : !last ? <span className="soft">nobody has it yet</span> : hit.length ? <><span className="tag redtag">{many(hit.length, "screen")}</span> <span className="small">{hit.join(", ")}</span></> : d.blind.includes(a.id) ? <span className="tag amber">not judged</span> : <span className="tag green">works</span>}</td>
          <td data-label={last ? "Force the update" : undefined}>{a.canForce && last > 0 ? <label><input type="checkbox" checked={forced} onChange={(e) => set({ forced: e.target.checked ? [...input.forced, a.id] : input.forced.filter((x) => x !== a.id) })} /> before Friday</label> : <span className="soft small">{last ? "not possible" : ""}</span>}</td></tr>; })}
    </tbody></table></div></section>;
}

function Later({ d, input, set }: { d: Decision; input: Input; set: (c: Partial<Input>) => void }) {
  return <div className="duo"><section className="panel"><h2>When each change is safe without a bridge</h2>
    <p className="row"><Num label="Safe when fewer sessions than" value={input.limit} min={1} max={1_000_000} onChange={(limit) => set({ limit })} /><span className="soft small">still need the old form on a Friday</span></p>
    {d.retire.length ? <ul className="plain">{d.retire.map((r) => <li key={r.at}><code>{r.at}</code> {r.fridays === null ? <b>not in sight</b> : r.fridays === 0 ? <b>now</b> : <b>after {many(r.fridays, "more Friday")}</b>}<br /><span className="small soft">{r.users.length ? `Needed by ${r.users.join(", ")}.` : "No counted app needs it."}{r.fridays === null && " At least one of them is not shrinking, or too slowly."}</span></li>)}</ul> : <p>Nothing waits: no counted app needs an old form.</p>}
    <p className="small soft">Each version is assumed to keep falling at the pace of the last four Fridays. One that grows counts as steady.</p></section>
    <section className="panel"><h2>Before the next app goes to the stores</h2>
      {d.newApps.length ? <ul className="plain">{d.newApps.map((n) => <li key={n.app + n.operation + n.at}><b>{n.app}</b>, <code>{n.operation}</code>: {n.ask ? <>ask for <code>{n.ask}</code> where it now asks for <code>{n.at}</code>.</> : <><code>{n.at}</code> is not in this release. Wait with this screen.</>}</li>)}</ul> : <p>Each app that waits for release works with the schema that ships.</p>}
      <p className="small soft">A version with no sessions last Friday counts as not in the stores. It was written for the proposed schema.</p></section></div>;
}
