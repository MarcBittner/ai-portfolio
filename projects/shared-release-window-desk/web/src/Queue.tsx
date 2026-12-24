import { useEffect, useRef, useState } from "react";
import { FindingCard } from "./Findings";
import type { Answer, Artefact, Change, Priority, Space, Step } from "./types";
import { breaks, moved, newChange } from "./view";

type Props = {
  space: Space; answer: Answer; selected: string; select: (id: string) => void; change: (space: Space) => void;
};

export function Queue({ space, answer, selected, select, change }: Props) {
  const detail = useRef<HTMLDivElement>(null);
  const index = Math.max(0, space.changes.findIndex((c) => c.id === selected));
  const current = space.changes[index];
  const steps = new Map(answer.queue.map((s) => [s.id, s]));

  function pick(id: string) {
    select(id);
    if (window.innerWidth < 900) requestAnimationFrame(() => detail.current?.scrollIntoView({ behavior: "smooth" }));
  }
  function add() {
    const made = newChange(space);
    change({ ...space, changes: [...space.changes, made] });
    pick(made.id);
  }
  function update(next: Change) {
    change({ ...space, changes: space.changes.map((c) => (c.id === current.id ? next : c)) });
    if (next.id !== current.id) select(next.id);
  }

  return (
    <div className="split">
      <div>
        <ol className="queue">
          {space.changes.map((c, i) => {
            const step = steps.get(c.id);
            const wrong = step ? breaks(step) : [];
            const first = wrong[0] ?? step?.findings[0];
            return (
              <li key={c.id} className={c.id === current?.id ? "on" : ""}>
                <button className="row" onClick={() => pick(c.id)} aria-current={c.id === current?.id}>
                  <span className="num">{i + 1}</span>
                  <span className="what">
                    <b>{c.title || c.id}</b>
                    <small>{[c.id, c.team, c.cluster].filter(Boolean).join(" · ")}</small>
                    {c.pipeline && <small className="green">✓ {c.pipeline} {c.run} passed</small>}
                  </span>
                  <span className={`says ${wrong.length ? "break" : first ? "warn" : "ok"}`}>
                    {first ? first.title : "Clear at this place"}
                  </span>
                </button>
                <span className="moves">
                  <button aria-label={`Move ${c.id} up`} disabled={!i}
                    onClick={() => change({ ...space, changes: moved(space.changes, i, -1) })}>↑</button>
                  <button aria-label={`Move ${c.id} down`} disabled={i === space.changes.length - 1}
                    onClick={() => change({ ...space, changes: moved(space.changes, i, 1) })}>↓</button>
                </span>
              </li>
            );
          })}
        </ol>
        <button onClick={add} disabled={space.changes.length >= 10}>Add a change</button>
        {space.changes.length >= 10 && <small> Ten is the most one window takes here.</small>}
      </div>
      <div ref={detail} className="detail">
        {current && <Detail key={current.id} space={space} item={current} step={steps.get(current.id)} update={update}
          remove={() => change({ ...space, changes: space.changes.filter((c) => c.id !== current.id) })} />}
      </div>
    </div>
  );
}

function Detail({ space, item, step, update, remove }: {
  space: Space; item: Change; step?: Step; update: (c: Change) => void; remove: () => void;
}) {
  const number = (key: "minutes" | "undo_minutes", low: number) => (
    <input type="number" min={low} max={720} value={item[key]}
      onChange={(e) => update({ ...item, [key]: Math.min(720, Math.max(low, Math.round(Number(e.target.value)) || low)) })} />
  );
  return (
    <>
      <h2>{item.title || item.id}</h2>
      {step?.one_way.map((o) => <p key={o} className="oneway"><b>One-way step.</b> {o}</p>)}
      {step?.findings.length === 0 && <p className="fine">Nothing else in the window gets in its way at this place in the queue.</p>}
      {step?.findings.map((f, i) => <FindingCard key={i} space={space} finding={f} />)}
      <h3>The change</h3>
      <div className="fields">
        <label>Name <input maxLength={80} value={item.title} onChange={(e) => update({ ...item, title: e.target.value })} /></label>
        <label>Cluster{" "}
          <select value={item.cluster} onChange={(e) => update({ ...item, cluster: e.target.value })}>
            {space.clusters.map((c) => <option key={c.name}>{c.name}</option>)}
          </select>
        </label>
        <label>Priority{" "}
          <select value={item.priority} onChange={(e) => update({ ...item, priority: e.target.value as Priority })}>
            <option value="must">Must go</option><option value="should">Should go</option><option value="could">Could wait</option>
          </select>
        </label>
        <label>Minutes to run {number("minutes", 1)}</label>
        <label>Minutes to undo {number("undo_minutes", 0)}</label>
        <label>Terraform state <input maxLength={80} value={item.state} onChange={(e) => update({ ...item, state: e.target.value })} /></label>
      </div>
      {item.artefacts.map((a, i) => (
        <Editor key={i} artefact={a}
          save={(next) => update({ ...item, artefacts: item.artefacts.map((old, j) => (j === i ? next : old)) })} />
      ))}
      <button className="quiet" onClick={remove}>Remove from the window</button>
    </>
  );
}

function Editor({ artefact, save }: { artefact: Artefact; save: (a: Artefact) => void }) {
  const [draft, setDraft] = useState(artefact);
  useEffect(() => setDraft(artefact), [artefact]);
  const dirty = draft.text !== artefact.text || draft.name !== artefact.name;
  async function load(file?: File) {
    if (file) setDraft({ name: file.name.slice(0, 80), text: (await file.text()).slice(0, 200_001) });
  }
  const long = draft.text.length > 200_000;
  return (
    <div className="editor">
      <label>
        <span><b>{draft.name}</b> Terraform plan JSON, CloudFormation change set, manifests or SQL</span>
        <textarea spellCheck={false} rows={14} value={draft.text} onChange={(e) => setDraft({ ...draft, text: e.target.value })} />
      </label>
      <div className="bar">
        <button className="main" disabled={!dirty || long} onClick={() => save(draft)}>Check this text</button>
        <button disabled={!dirty} onClick={() => setDraft(artefact)}>Undo edits</button>
        <label className="file">Open a file <input type="file" onChange={(e) => load(e.target.files?.[0])} /></label>
        {long && <small className="break">Too long. The limit is 200,000 characters.</small>}
      </div>
    </div>
  );
}
