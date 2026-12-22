import { randomUUID } from "node:crypto";
import { readFile } from "node:fs/promises";
import { createServer } from "node:http";
import { createHTTPHandler } from "@trpc/server/adapters/standalone";
import { WebSocketServer } from "ws";
import { Rooms } from "./room.ts";
import { appRouter, roomId } from "./router.ts";

const rooms = new Rooms();
const trpc = createHTTPHandler({ router: appRouter, createContext: () => ({ rooms }), basePath: "/trpc/", maxBodySize: 16_384 });

const FILES: Record<string, [string, string]> = {
  "/": ["index.html", "text/html; charset=utf-8"],
  "/main.js": ["main.js", "text/javascript"],
  "/main.css": ["main.css", "text/css"],
};

const server = createServer(async (req, res) => {
  const path = (req.url ?? "/").split("?")[0];
  if (path === "/health") return void res.writeHead(200, { "content-type": "application/json" }).end('{"ok":true}');
  if (path.startsWith("/trpc/")) return void trpc(req, res);
  const file = FILES[path];
  if (!file) return void res.writeHead(404).end("not found");
  try {
    const body = await readFile(new URL(`./web/${file[0]}`, import.meta.url));
    res.writeHead(200, { "content-type": file[1], "cache-control": "no-cache" }).end(body);
  } catch {
    res.writeHead(500).end("front end not built");
  }
});

const sockets = new WebSocketServer({ server, path: "/room", maxPayload: 2048 });

sockets.on("connection", (ws, req) => {
  ws.on("error", () => ws.terminate());
  const query = new URLSearchParams((req.url ?? "").split("?")[1]);
  const id = roomId.safeParse(query.get("room"));
  const name = (query.get("who") ?? "Guest").slice(0, 20);
  if (!id.success) return ws.close(1008, "bad room");
  let room;
  try {
    room = rooms.get(id.data);
  } catch {
    return ws.close(1013, "busy");
  }
  if (room.peers.size >= 8) return ws.close(1013, "room full");
  const peer = randomUUID().slice(0, 8);
  const off = room.subscribe((s) => ws.send(JSON.stringify(s)));
  room.join({ id: peer, name, selected: null });
  ws.on("message", (data) => {
    try {
      const msg = JSON.parse(String(data)) as { select?: unknown };
      if (typeof msg.select === "string" || msg.select === null) room.select(peer, msg.select?.slice(0, 40) ?? null);
    } catch {
      ws.close(1003, "bad message");
    }
  });
  const ping = setInterval(() => ws.ping(), 25_000);
  ws.on("close", () => {
    clearInterval(ping);
    off();
    room.leave(peer);
  });
});

server.listen(Number(process.env.PORT ?? 8080), () => console.log("listening"));
process.on("SIGTERM", () => process.exit(0));
