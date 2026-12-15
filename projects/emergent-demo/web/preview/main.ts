import { BRIDGE_VERSION, parseToPreview, type FromPreview } from "../core/bridge";
import { renderInto } from "./dom";
import "./preview.css";

const host = document.getElementById("app")!;

function send(msg: FromPreview) {
  window.parent.postMessage(msg, "*");
}

window.addEventListener("message", (event) => {
  if (event.source !== window.parent) return;
  const msg = parseToPreview(event.data);
  if (!msg) return;
  const r = renderInto(host, msg.tree, msg.fresh);
  send({ v: BRIDGE_VERSION, type: "rendered", rev: msg.rev, nodes: r.nodes, domRows: r.domRows, ms: r.ms });
});

host.addEventListener("click", (e) => {
  const id = (e.target as HTMLElement).closest<HTMLElement>("[data-node-id]")?.dataset.nodeId;
  if (id) send({ v: BRIDGE_VERSION, type: "select", id });
});

send({ v: BRIDGE_VERSION, type: "ready" });
