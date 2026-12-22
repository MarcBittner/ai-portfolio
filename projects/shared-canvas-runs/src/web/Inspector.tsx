import { useEffect, useState } from "react";
import { SPECS, type CanvasNode } from "../shared/graph.ts";
import { useStore } from "./store.ts";

export function Inspector() {
  const node = useStore((s) => s.snap?.graph.nodes.find((n) => n.id === s.selected));
  if (!node)
    return (
      <section>
        <h2>Selected node</h2>
        <p className="muted">Click a node to edit it.</p>
      </section>
    );
  return <Editor key={node.id} node={node} />;
}

function Editor({ node }: { node: CanvasNode }) {
  const send = useStore((s) => s.send);
  const select = useStore((s) => s.select);
  const run = useStore((s) => s.snap?.runs[node.id]);
  const asset = useStore((s) => (run?.assetKey ? s.snap?.assets[run.assetKey] : undefined));
  const [draft, setDraft] = useState<{ text: string; base: number } | null>(null);
  const spec = SPECS[node.kind];
  const changedUnderneath = draft !== null && draft.base !== node.version;

  useEffect(() => {
    if (draft && draft.text === node.text) setDraft(null);
  }, [draft, node.text]);

  const save = async () => {
    if (!draft) return;
    await send({ type: "edit", id: node.id, baseVersion: draft.base, text: draft.text });
    setDraft(null);
  };

  return (
    <section className="inspector">
      <h2>{spec.label}</h2>
      {spec.field && (
        <label>
          {spec.field}
          <textarea
            rows={3}
            maxLength={300}
            value={draft?.text ?? node.text}
            onChange={(e) => setDraft({ text: e.target.value, base: draft?.base ?? node.version })}
          />
        </label>
      )}
      {changedUnderneath && <p className="warn">Someone changed this to “{node.text}” while you were typing.</p>}
      {spec.field && (
        <button onClick={save} disabled={!draft}>
          Save change
        </button>
      )}
      {spec.models.length > 1 && (
        <label>
          Model
          <select value={node.model} onChange={(e) => send({ type: "edit", id: node.id, baseVersion: node.version, model: e.target.value })}>
            {spec.models.map((m) => (
              <option key={m}>{m}</option>
            ))}
          </select>
        </label>
      )}
      {asset && (
        <dl>
          <dt>Asset</dt>
          <dd>{asset.key.slice(0, 12)}</dd>
          <dt>Built from</dt>
          <dd>{asset.inputs.length ? asset.inputs.map((k) => k.slice(0, 8)).join(", ") : "your text"}</dd>
        </dl>
      )}
      <button
        className="plain"
        onClick={() => {
          send({ type: "remove", id: node.id });
          select(null);
        }}
      >
        Remove node
      </button>
    </section>
  );
}
