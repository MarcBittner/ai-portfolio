import { useEffect, useRef, useState } from "react";
import { BRIDGE_VERSION, parseFromPreview } from "./core/bridge";
import { useWorkbench } from "./store";

interface Ack {
  rev: number;
  nodes: number;
  domRows: number;
  ms: number;
}

export function Preview() {
  const frame = useRef<HTMLIFrameElement>(null);
  const ready = useRef(false);
  const started = useRef(performance.now());
  const { page, rev, fresh } = useWorkbench();
  const setMetrics = useWorkbench((s) => s.setMetrics);
  const latest = useRef({ page, rev, fresh });
  latest.current = { page, rev, fresh };
  const [ack, setAck] = useState<Ack | null>(null);
  const [selected, setSelected] = useState<string>("");

  const post = () => {
    const { page: tree, rev: r, fresh: f } = latest.current;
    frame.current?.contentWindow?.postMessage({ v: BRIDGE_VERSION, type: "render", rev: r, tree, fresh: f }, "*");
  };

  useEffect(() => {
    const onMessage = (e: MessageEvent) => {
      if (e.source !== frame.current?.contentWindow) return;
      const m = parseFromPreview(e.data);
      if (!m) return;
      if (m.type === "ready") {
        ready.current = true;
        post();
      } else if (m.type === "rendered") {
        setAck({ rev: m.rev, nodes: m.nodes, domRows: m.domRows, ms: m.ms });
        const cur = useWorkbench.getState().metrics;
        setMetrics({ ttfrMs: cur.ttfrMs ?? performance.now() - started.current, domRows: m.domRows });
      } else {
        setSelected(m.id);
      }
    };
    window.addEventListener("message", onMessage);
    return () => window.removeEventListener("message", onMessage);
  }, [setMetrics]);

  useEffect(() => {
    if (ready.current) post();
  }, [rev]);

  return (
    <div>
      <iframe
        ref={frame}
        title="Sandboxed preview of the generated app"
        className="preview-frame"
        src="/preview.html"
        sandbox="allow-scripts"
        data-testid="preview"
      />
      <p className="muted small" data-testid="bridge-status">
        Sandbox: scripts only, no same-origin access, no forms, no popups. The page talks to it through typed messages.
        {ack ? ` Last message: render rev ${ack.rev} acknowledged, ${ack.nodes} nodes, ${ack.domRows} table rows in the DOM, ${ack.ms} ms.` : " Waiting for the preview to start."}
        {selected ? ` Selected in preview: ${selected}.` : ""}
      </p>
    </div>
  );
}
