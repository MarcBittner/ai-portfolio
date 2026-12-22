import { Handle, Position, type Node, type NodeProps } from "@xyflow/react";
import { COST, SPECS } from "../shared/graph.ts";
import { me, useStore } from "./store.ts";

export type ShotNode = Node<Record<string, never>, "shot">;

export function statusOf(run: { status: string; stale: boolean } | undefined) {
  if (!run) return "not run";
  if (run.stale) return "out of date";
  return run.status === "cached" ? "reused" : run.status;
}

export function CanvasNode({ id }: NodeProps<ShotNode>) {
  const node = useStore((s) => s.snap?.graph.nodes.find((n) => n.id === id));
  const run = useStore((s) => s.snap?.runs[id]);
  const asset = useStore((s) => (run?.assetKey ? s.snap?.assets[run.assetKey] : undefined));
  const others = useStore((s) => s.snap?.peers.filter((p) => p.selected === id && p.name !== me).map((p) => p.name).join(", "));
  const mine = useStore((s) => s.selected === id);
  if (!node) return null;
  const spec = SPECS[node.kind];
  const status = statusOf(run);
  return (
    <div className={`node ${status.replace(/ /g, "-")}${mine ? " mine" : ""}${others ? " theirs" : ""}`}>
      {spec.inputs.length > 0 && <Handle type="target" position={Position.Left} />}
      {others && <div className="peer-tag">{others}</div>}
      <div className="node-head">
        <b>{spec.label}</b>
        <span className="badge">{status}</span>
      </div>
      {asset && asset.media !== "text" ? <img src={asset.content} alt={`${spec.label} result`} /> : <p>{asset?.content ?? (node.text || "No result yet")}</p>}
      {run?.error && <p className="err">{run.error}</p>}
      <small>{node.model ? `${node.model} · ${COST[node.model]} ${COST[node.model] === 1 ? "credit" : "credits"}` : "typed by you"}</small>
      <Handle type="source" position={Position.Right} />
    </div>
  );
}
