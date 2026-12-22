import { createServer, type Server } from "node:http";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { WebSocketServer, type WebSocket } from "ws";
import { apply, emptyDoc, live, seedOps, validOp, type Doc, type Op, type Plain } from "./doc.js";

export type Version = { name: string; by: string; blocks: Plain[] };
type Room = { doc: Doc; log: Op[]; versions: Version[]; clients: Set<WebSocket>; used: number };

const MAX_ROOMS = 200;
export const MAX_OPS = 4000;
const MAX_CLIENTS = 12;

export function createRooms() {
  const rooms = new Map<string, Room>();
  return (id: string): Room | null => {
    let room = rooms.get(id);
    if (!room) {
      if (rooms.size >= MAX_ROOMS) {
        const idle = [...rooms].filter(([, r]) => !r.clients.size).sort((a, b) => a[1].used - b[1].used)[0];
        if (!idle) return null;
        rooms.delete(idle[0]);
      }
      room = { doc: emptyDoc(), log: [], versions: [], clients: new Set(), used: 0 };
      for (const op of seedOps()) { apply(room.doc, op); room.log.push(op); }
      room.versions.push({ name: "Opening scheme", by: "seed", blocks: live(room.doc) });
      rooms.set(id, room);
    }
    room.used = Date.now();
    return room;
  };
}

export function start(port: number, publicDir: string): Server {
  const files: Record<string, [string, string]> = { "/": ["index.html", "text/html; charset=utf-8"], "/app.js": ["app.js", "text/javascript"] };
  const server = createServer((req, res) => {
    const path = (req.url ?? "/").split("?")[0];
    if (path === "/health") return void res.writeHead(200, { "content-type": "application/json" }).end('{"status":"ok"}');
    const file = files[path];
    if (!file) return void res.writeHead(404).end("not found");
    res.writeHead(200, { "content-type": file[1], "cache-control": "no-cache" }).end(readFileSync(join(publicDir, file[0])));
  });

  const roomFor = createRooms();
  const wss = new WebSocketServer({ server, path: "/sync", maxPayload: 64 * 1024 });
  const send = (ws: WebSocket, msg: object) => ws.readyState === ws.OPEN && ws.send(JSON.stringify(msg));

  wss.on("connection", (ws) => {
    let room: Room | null = null;
    const others = (msg: object) => room?.clients.forEach((c) => c !== ws && send(c, msg));
    const everyone = (msg: object) => room?.clients.forEach((c) => send(c, msg));
    ws.on("error", () => ws.close());
    ws.on("close", () => room?.clients.delete(ws));
    ws.on("message", (data) => {
      let m: any;
      try { m = JSON.parse(String(data)); } catch { return; }
      if (m?.type === "join" && !room && typeof m.room === "string" && /^[a-z0-9]{4,16}$/.test(m.room)) {
        room = roomFor(m.room);
        if (!room || room.clients.size >= MAX_CLIENTS) { room = null; return void ws.close(1013, "busy"); }
        room.clients.add(ws);
        const since = Number.isInteger(m.since) && m.since >= 0 && m.since <= room.log.length ? m.since : 0;
        send(ws, { type: "ops", ops: room.log.slice(since), seq: room.log.length });
        send(ws, { type: "versions", versions: room.versions });
        return;
      }
      if (!room) return;
      room.used = Date.now();
      if (m?.type === "ops" && Array.isArray(m.ops)) {
        const ops: Op[] = m.ops.filter(validOp);
        if (room.log.length + ops.length > MAX_OPS) return void send(ws, { type: "full" });
        for (const op of ops) { apply(room.doc, op); room.log.push(op); }
        everyone({ type: "ops", ops, seq: room.log.length });
      } else if (m?.type === "save" && typeof m.name === "string" && m.name.trim()) {
        room.versions.push({ name: m.name.trim().slice(0, 40), by: String(m.by).slice(0, 24), blocks: live(room.doc) });
        if (room.versions.length > 20) room.versions.splice(1, 1);
        everyone({ type: "versions", versions: room.versions });
      } else if (m?.type === "select" && (m.id === null || typeof m.id === "string")) {
        others({ type: "select", id: m.id && m.id.slice(0, 24), by: String(m.by).slice(0, 24) });
      }
    });
  });
  server.listen(port);
  return server;
}
