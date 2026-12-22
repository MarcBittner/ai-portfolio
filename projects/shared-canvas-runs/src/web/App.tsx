import { Background, Controls, ReactFlow, ReactFlowProvider, useNodesState, useReactFlow } from "@xyflow/react";
import { useEffect, useMemo, useRef, useState } from "react";
import { COST, SPECS, type Kind } from "../shared/graph.ts";
import { CanvasNode, statusOf, type ShotNode } from "./CanvasNode.tsx";
import { Inspector } from "./Inspector.tsx";
import { me, randomId, useStore } from "./store.ts";

const nodeTypes = { shot: CanvasNode };
const TEAMMATE = "Sam (simulated)";

function Canvas() {
  const graph = useStore((s) => s.snap?.graph);
  const send = useStore((s) => s.send);
  const select = useStore((s) => s.select);
  const [nodes, setNodes, onNodesChange] = useNodesState<ShotNode>([]);
  const flow = useReactFlow();
  const count = useRef(0);

  useEffect(() => {
    if (!graph) return;
    setNodes((old) =>
      graph.nodes.map((n) => {
        const prev = old.find((o) => o.id === n.id);
        return { ...prev, id: n.id, type: "shot" as const, data: {}, position: prev?.dragging ? prev.position : { x: n.x, y: n.y } };
      }),
    );
    if (graph.nodes.length !== count.current) {
      count.current = graph.nodes.length;
      setTimeout(() => flow.fitView({ padding: 0.08, duration: 300 }), 80);
    }
  }, [graph, setNodes, flow]);

  const edges = useMemo(() => (graph?.edges ?? []).map((e) => ({ ...e })), [graph?.edges]);

  return (
    <ReactFlow
      nodes={nodes}
      edges={edges}
      nodeTypes={nodeTypes}
      onNodesChange={(changes) => onNodesChange(changes.filter((c) => c.type !== "remove"))}
      onNodeDragStop={(_, n) => send({ type: "move", id: n.id, x: n.position.x, y: n.position.y })}
      onNodeClick={(_, n) => select(n.id)}
      onPaneClick={() => select(null)}
      onConnect={(c) => send({ type: "connect", source: c.source, target: c.target })}
      onEdgeDoubleClick={(_, e) => send({ type: "disconnect", edge: e.id })}
      deleteKeyCode={null}
      colorMode="dark"
      minZoom={0.2}
      fitView
    >
      <Background />
      <Controls showInteractive={false} />
    </ReactFlow>
  );
}

function Results() {
  const snap = useStore((s) => s.snap);
  const select = useStore((s) => s.select);
  if (!snap) return null;
  const t = snap.totals;
  return (
    <section className="results">
      <h2>Last run</h2>
      <p className="summary" data-testid="summary">
        {snap.running
          ? "Running…"
          : t
            ? `${t.made} made · ${t.reused} reused · ${t.failed} failed · ${t.spent} credits spent · ${t.saved} saved`
            : "Press Run flow."}
      </p>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Step</th>
              <th>Model</th>
              <th>Status</th>
              <th>Tries</th>
              <th>Credits</th>
              <th>Asset</th>
            </tr>
          </thead>
          <tbody>
            {snap.graph.nodes.map((n) => {
              const run = snap.runs[n.id];
              return (
                <tr key={n.id} onClick={() => select(n.id)}>
                  <td>{SPECS[n.kind].label}</td>
                  <td>{n.model || "-"}</td>
                  <td>{statusOf(run)}</td>
                  <td>{run?.attempts ?? "-"}</td>
                  <td>{run?.status === "done" ? (COST[n.model] ?? 0) : 0}</td>
                  <td className="mono">{run?.assetKey?.slice(0, 8) ?? "-"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export function App() {
  const { snap, online, error, run, reset, send } = useStore();
  const [countdown, setCountdown] = useState(0);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!countdown) return;
    const timer = setTimeout(() => {
      if (countdown === 1) {
        const brief = useStore.getState().snap?.graph.nodes.find((n) => n.kind === "brief");
        if (brief)
          send({ type: "edit", id: brief.id, baseVersion: brief.version, text: "A keeper's daughter rows out to meet him at dawn" }, TEAMMATE);
      }
      setCountdown(countdown - 1);
    }, 1000);
    return () => clearTimeout(timer);
  }, [countdown, send]);

  const addNode = (kind: Kind) => {
    const bottom = Math.max(0, ...(snap?.graph.nodes.map((n) => n.y) ?? []));
    send({ type: "add", id: `${kind}-${randomId().slice(0, 4)}`, kind, x: 290, y: bottom + 240 });
  };

  return (
    <>
      <header>
        <div>
          <h1>Shot board</h1>
          <p>A shared canvas where a team wires up a shot, runs the models, and pays only for what changed. All data is invented and the models are stand-ins.</p>
        </div>
        <div className="toolbar">
          <button className="primary" onClick={run} disabled={!snap || snap.running}>
            {snap?.running ? "Running…" : "Run flow"}
          </button>
          <button onClick={() => setCountdown(5)} disabled={!snap || countdown > 0}>
            {countdown ? `Teammate edits in ${countdown}…` : "Teammate edits the brief in 5 s"}
          </button>
          <button
            onClick={() => {
              navigator.clipboard?.writeText(location.href).catch(() => {});
              setCopied(true);
              window.open(location.href, "_blank", "noopener");
            }}
          >
            {copied ? "Opened" : "Open second window"}
          </button>
          <select aria-label="Add node" value="" onChange={(e) => e.target.value && addNode(e.target.value as Kind)}>
            <option value="">Add node…</option>
            {Object.entries(SPECS).map(([k, s]) => (
              <option key={k} value={k}>
                {s.label}
              </option>
            ))}
          </select>
          <button onClick={reset} disabled={!snap || snap.running}>
            Reset canvas
          </button>
        </div>
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
      </header>
      <main>
        <div className="canvas">
          <ReactFlowProvider>
            <Canvas />
          </ReactFlowProvider>
        </div>
        <aside>
          <Inspector />
          <section>
            <h2>On this canvas</h2>
            <ul className="peers">
              {snap?.peers.map((p) => (
                <li key={p.id}>
                  {p.name}
                  {p.name === me ? " (you)" : ""}
                </li>
              ))}
            </ul>
            {!online && <p className="warn">Connecting…</p>}
            <ul className="log">
              {snap?.log.map((l, i) => <li key={i}>{l}</li>)}
            </ul>
          </section>
        </aside>
        <Results />
      </main>
    </>
  );
}
