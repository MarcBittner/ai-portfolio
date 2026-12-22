import { test } from "node:test";
import assert from "node:assert/strict";
import { once } from "node:events";
import type { AddressInfo } from "node:net";
import { WebSocket } from "ws";
import { apply, emptyDoc, fingerprint, makeOp, type Doc, type Op } from "../src/doc.js";
import { start } from "../src/server.js";

async function client(port: number, since = 0, doc: Doc = emptyDoc()) {
  const ws = new WebSocket(`ws://127.0.0.1:${port}/sync`);
  const got: any[] = [];
  let wake = () => {};
  ws.on("message", (d) => { got.push(JSON.parse(String(d))); wake(); });
  await once(ws, "open");
  ws.send(JSON.stringify({ type: "join", room: "room1", since }));
  let seq = since;
  const nextOps = async () => {
    for (;;) {
      const i = got.findIndex((m) => m.type === "ops");
      if (i >= 0) { const [m] = got.splice(i, 1); m.ops.forEach((o: Op) => apply(doc, o)); seq = m.seq; return m.ops as Op[]; }
      await new Promise<void>((r) => (wake = r));
    }
  };
  await nextOps();
  return { ws, doc, nextOps, seq: () => seq };
}

test("an editor who reconnects gets what it missed and both ends agree", async () => {
  const server = start(0, ".");
  await once(server, "listening");
  const { port } = server.address() as AddressInfo;
  const ana = await client(port);
  const ben = await client(port);
  const benSeq = ben.seq();
  ben.ws.close();
  const offline = makeOp(ben.doc, "Ben", "Tower A", "floors", 9);
  apply(ben.doc, offline);
  ana.ws.send(JSON.stringify({ type: "ops", ops: [makeOp(ana.doc, "Ana", "Tower A", "floors", 16)] }));
  await ana.nextOps();
  const back = await client(port, benSeq, ben.doc);
  back.ws.send(JSON.stringify({ type: "ops", ops: [offline] }));
  await back.nextOps();
  await ana.nextOps();
  assert.equal(fingerprint(ana.doc), fingerprint(back.doc));
  ana.ws.close();
  back.ws.close();
  server.close();
});
