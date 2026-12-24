import { useMemo, useState } from "react";
import { check, repair, undo, type Check, type Step } from "./core/change";
import { runSheet } from "./core/runsheet";
import { clock, minutes, type SiteRead } from "./core/site";
import type { Change, Health } from "./core/types";
import { afterwards, headline } from "./core/words";
import { Day } from "./Day";
import type { State } from "./store";

interface Props {
  state: State;
  update: (patch: Partial<State> | ((s: State) => State)) => void;
  read: SiteRead;
  openFiles: () => void;
}

const MAX_LINES = 400;

export function ChangeDesk({ state, update, read, openFiles }: Props) {
  const change = state.changes.find((c) => c.id === state.selected)!;
  const [editing, setEditing] = useState(!change.text);
  const { site, errors, unread } = read;
  const now = minutes(state.now);
  const accepted = state.accepted[change.id];
  const tooLong = change.text.split("\n").length > MAX_LINES;
  const ready = !errors.length && Object.keys(site.switches).length > 0 && now !== null && !tooLong;

  const result = useMemo(() => {
    if (!ready || now === null) return null;
    const goal = site.services.some((s) => s.name === change.goal) ? change.goal : "";
    const known = { ...change, goal };
    const c = check(site, known, now, accepted);
    const back = undo(site, c.switches);
    return { c, known, back, fix: c.verdict === "stop" ? repair(site, known, accepted) : null, sheet: runSheet(site, known, c, back) };
  }, [ready, now, site, change, accepted]);

  const edit = (patch: Partial<Change>) =>
    update((s) => ({ ...s, changes: s.changes.map((c) => (c.id === change.id ? { ...c, ...patch } : c)) }));
  const select = (id: string) => {
    update({ selected: id });
    setEditing(!state.changes.find((c) => c.id === id)!.text);
  };
  const add = () => {
    const blank = state.changes.find((c) => c.id.startsWith("own-") && !c.text.trim());
    if (blank) return select(blank.id);
    const id = `own-${Date.now()}`;
    update((s) => s.changes.some((c) => c.id.startsWith("own-") && !c.text.trim()) ? s : ({
      ...s,
      changes: [...s.changes, { id, title: `My change ${s.changes.filter((c) => c.id.startsWith("own-")).length + 1}`, ask: "", goal: "", text: "" }],
      originals: { ...s.originals, [id]: "" },
      selected: id,
    }));
    setEditing(true);
  };
  const original = state.originals[change.id] ?? "";
  const live = now === null ? [] : site.shoots.filter((s) => s.start <= now && now < s.end);

  return (
    <>
      <section className="tickets" aria-label="Changes waiting">
        <span>Changes waiting:</span>
        {state.changes.map((c) => (
          <button key={c.id} aria-pressed={c.id === change.id} onClick={() => select(c.id)}>{c.title}</button>
        ))}
        <button className="quiet" onClick={add}>New change</button>
      </section>

      {result ? <VerdictPanel change={result.known} result={result} live={live.map((s) => s.name)}
        useFix={() => { edit({ text: result.fix!.text }); setEditing(false); }}
        waitUntil={(t) => update({ now: clock(t) })} /> : (
        <section className="verdict unknown">
          <h1>{errors.length ? "The building files need a fix first." : now === null ? "Set the time first." : tooLong ? `Check at most ${MAX_LINES} lines at once.` : "Load your switch configs first."}</h1>
          <p>{errors.length ? `${errors[0].file}, line ${errors[0].line}: ${errors[0].text}.` : "Then this page can tell what a change would do."}</p>
          <div className="actions"><button onClick={openFiles}>Open building files</button></div>
        </section>
      )}

      <Day shoots={site.shoots} now={now} time={state.now} setTime={(t) => update({ now: t })} check={result?.c ?? null} />

      <div className="split">
        <section className="panel">
          <div className="head">
            <h2>The change, line by line</h2>
            <div className="actions">
              <button onClick={() => setEditing(!editing)}>{editing ? "Show line by line" : "Edit commands"}</button>
              {change.text !== original && original && <button className="quiet" onClick={() => edit({ text: original })}>Put the original back</button>}
            </div>
          </div>
          {change.ask && <p>{change.ask}</p>}
          <label className="goal">
            It should get this working:
            <select value={site.services.some((s) => s.name === change.goal) ? change.goal : ""} onChange={(e) => edit({ goal: e.target.value })}>
              <option value="">nothing new</option>
              {site.services.map((s) => <option key={s.name}>{s.name}</option>)}
            </select>
          </label>
          {editing ? (
            <>
              <textarea aria-label="Commands" spellCheck={false} rows={16} value={change.text} onChange={(e) => edit({ text: e.target.value })}
                placeholder={`! switch: ${Object.keys(site.switches)[0] ?? "name"}\ninterface Gi1/0/1\n shutdown`} />
              <p className="small">Name the switch with a line such as <code>! switch: {Object.keys(site.switches)[0] ?? "name"}</code>. Short forms such as <code>int gi1/0/1</code> are fine.</p>
            </>
          ) : result && <Lines steps={result.c.steps} />}
        </section>

        <section className="panel">
          <h2>What works afterwards</h2>
          {result && <Services check={result.c} change={result.known} live={live.flatMap((s) => s.uses)} accepted={accepted ?? []}
            accept={(name, on) => update((s) => {
              const list = (s.accepted[change.id] ?? []).filter((x) => x !== name);
              return { ...s, accepted: { ...s.accepted, [change.id]: on ? [...list, name] : list } };
            })} />}
          <Unread unread={unread} openFiles={openFiles} />
        </section>
      </div>

      {result && (result.c.verdict === "go" || result.c.verdict === "hold") && <Sheet key={result.sheet.text} result={result} />}
    </>
  );
}

interface Result {
  c: Check;
  known: Change;
  back: ReturnType<typeof undo>;
  fix: ReturnType<typeof repair>;
  sheet: ReturnType<typeof runSheet>;
}

function VerdictPanel({ change, result, live, useFix, waitUntil }: { change: Change; result: Result; live: string[]; useFix: () => void; waitUntil: (t: number) => void }) {
  const { c, fix } = result;
  const { title, text } = headline(c, change);
  const start = c.window.start;
  return (
    <section className={`verdict ${c.verdict}`} aria-live="polite">
      <p className="live">{live.length ? `Shoot running now: ${live.join(", ")}` : "No shoot is running now"}</p>
      <h1>{title}</h1>
      <p>{text}</p>
      {c.accepted.length > 0 && <p>Meant to stop: {c.accepted.map((h) => h.service).join(", ")}.</p>}
      {fix && (
        <div className="fix">
          <strong>{fix.empty ? "No part of this change is safe:" : "This version passes the same check:"}</strong>
          <ul>{fix.notes.map((n) => <li key={n}>{n}</li>)}</ul>
          <button onClick={useFix}>Use the corrected commands</button>
        </div>
      )}
      {c.verdict === "stop" && !fix && (
        <p>{c.refused.length ? "Correct the refused line, then check again." : "No simple correction passes the check. Someone has to rewrite these lines."}</p>
      )}
      {c.verdict === "hold" && start !== null && (
        <div className="actions"><button onClick={() => waitUntil(start)}>Move the clock to {clock(start)}</button></div>
      )}
    </section>
  );
}

const EFFECT: Record<Step["kind"], string> = { ok: "Changes the switch", noop: "", refused: "Refused", unjudged: "Not judged", comment: "", lost: "Never arrives." };

function Lines({ steps }: { steps: Step[] }) {
  if (!steps.length) return <p>No commands yet. Press Edit commands.</p>;
  return (
    <ol className="lines">
      {steps.map((s) => (
        <li key={s.n} className={s.broke.length ? "bad" : s.kind}>
          <span className="n">{s.n}</span>
          <code>{s.text}</code>
          <span className="effect">
            {s.broke.length ? `Takes down or disturbs ${s.broke.length}: ${s.broke.join(", ")}. ` : ""}
            {s.healed.length ? `Gets working: ${s.healed.join(", ")}. ` : ""}
            {!s.broke.length && !s.healed.length && EFFECT[s.kind]}
            {s.note && ` ${s.note}`}
          </span>
        </li>
      ))}
    </ol>
  );
}

function Services({ check: c, change, live, accepted, accept }: { check: Check; change: Change; live: string[]; accepted: string[]; accept: (name: string, on: boolean) => void }) {
  const before = new Map(c.before.map((h) => [h.service, h]));
  const bad = new Set([...c.worse, ...c.accepted].map((h) => h.service));
  const order = (h: Health) => (bad.has(h.service) ? 0 : h.service === change.goal ? 1 : live.includes(h.service) ? 2 : 3);
  const rows = [...c.after].sort((a, b) => order(a) - order(b));
  if (!rows.length) return <p>No services are listed in the building files, so nothing can be checked.</p>;
  return (
    <div className="scroll">
      <table className="services">
        <thead><tr><th>Service</th><th>Today</th><th>Afterwards</th><th>Why</th></tr></thead>
        <tbody>
          {rows.map((h) => (
            <tr key={h.service} className={bad.has(h.service) ? "bad" : ""}>
              <td>
                <b>{h.service}</b>
                {live.includes(h.service) && <span className="tag">on air</span>}
                {h.service === change.goal && <span className="tag goal-tag">the goal</span>}
              </td>
              <td>{afterwards(before.get(h.service)!)}</td>
              <td className={afterwards(h, before.get(h.service)) === "Still down" ? "" : h.level}>{afterwards(h, before.get(h.service))}</td>
              <td>
                {h.reasons[0]?.text ?? [...new Set(h.hops.map((x) => x.sw))].join(" to ")}
                {bad.has(h.service) && (
                  <label className="meant">
                    <input type="checkbox" checked={accepted.includes(h.service)} onChange={(e) => accept(h.service, e.target.checked)} /> This is meant to stop
                  </label>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Unread({ unread, openFiles }: { unread: SiteRead["unread"]; openFiles: () => void }) {
  const total = Object.values(unread).reduce((n, lines) => n + lines.length, 0);
  if (!total) return null;
  return (
    <p className="small">
      {total} config {total === 1 ? "line is" : "lines are"} outside this check, such as <code>{Object.values(unread).flat()[0].text}</code>.{" "}
      <button className="link" onClick={openFiles}>See them all</button>
    </p>
  );
}

function Sheet({ result }: { result: Result }) {
  const { sheet, back, c, known } = result;
  const [copied, setCopied] = useState("");
  const copy = () =>
    Promise.resolve(navigator.clipboard?.writeText(sheet.text) ?? Promise.reject(new Error("no clipboard")))
      .then(() => setCopied("Copied"), () => setCopied("The browser blocked copying. Use Download run sheet."));
  const download = () => {
    const url = URL.createObjectURL(new Blob([sheet.text], { type: "text/plain" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = `run-sheet-${known.title.toLowerCase().replace(/[^a-z0-9]+/g, "-")}.txt`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  return (
    <section className="panel sheet">
      <div className="head">
        <h2>Run sheet{c.window.start !== null ? ` for ${clock(c.window.start)}` : ""}</h2>
        <div className="actions">
          <button onClick={copy}>Copy run sheet</button>
          <button onClick={download}>Download run sheet</button>
          <span role="status">{copied}</span>
        </div>
      </div>
      <p>{back.exact ? "The undo was replayed: every switch ends exactly where it started." : "The undo does not restore everything. Do not rely on it."}</p>
      <pre tabIndex={0}>{sheet.text}</pre>
    </section>
  );
}
