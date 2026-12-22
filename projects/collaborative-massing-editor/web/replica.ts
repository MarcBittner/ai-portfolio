import { apply, emptyDoc, type Conflict, type Doc, type Op } from "../src/doc.js";
import type { Version } from "../src/server.js";

/** One architect's copy of the model: edits apply locally first and reach the server when connected. */
export class Replica {
  doc: Doc = emptyDoc();
  online = true;
  connected = false;
  full = false;
  seq = 0;
  outbox: Op[] = [];
  conflicts = new Map<string, Conflict>();
  versions: Version[] = [];
  peers = new Map<string, string>();
  private ws: WebSocket | null = null;
  private selected: string | null = null;

  constructor(readonly name: string, readonly id: string, private room: string, private changed: () => void) {}

  connect(): void {
    this.online = true;
    const ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/sync`);
    this.ws = ws;
    ws.onopen = () => {
      ws.send(JSON.stringify({ type: "join", room: this.room, since: this.seq }));
      this.connected = true;
      this.flush();
      this.select(this.selected);
      this.changed();
    };
    ws.onmessage = (e) => {
      if (this.ws !== ws) return;
      const m = JSON.parse(e.data);
      if (m.type === "ops") {
        for (const op of m.ops as Op[]) this.receive(op);
        this.seq = m.seq;
      } else if (m.type === "versions") this.versions = m.versions;
      else if (m.type === "full") this.full = true;
      else if (m.type === "select") m.id ? this.peers.set(m.by, m.id) : this.peers.delete(m.by);
      this.changed();
    };
    ws.onclose = () => {
      if (this.ws !== ws) return;
      this.connected = false;
      this.changed();
      // A server restart empties the room, so start again from its copy.
      if (this.online) setTimeout(() => this.online && this.ws === ws && (this.reset(), this.connect()), 1500);
    };
    this.changed();
  }

  disconnect(): void {
    this.online = false;
    this.connected = false;
    const ws = this.ws;
    this.ws = null;
    ws?.close();
    this.peers.clear();
    this.changed();
  }

  private reset(): void {
    this.doc = emptyDoc();
    this.seq = 0;
    this.outbox = [];
    this.conflicts.clear();
  }

  private receive(op: Op): void {
    const mine = this.outbox.findIndex((o) => o.id === op.id && o.key === op.key && o.s.t === op.s.t && o.s.by === op.s.by);
    if (mine >= 0) this.outbox.splice(mine, 1);
    const clash = apply(this.doc, op);
    const key = `${op.id}/${op.key}`;
    if (clash) this.conflicts.set(key, clash);
    else if (op.base && this.conflicts.get(key)?.kept.s.t === op.base.t) this.conflicts.delete(key);
  }

  edit(ops: Op[]): void {
    for (const op of ops) {
      apply(this.doc, op);
      this.conflicts.delete(`${op.id}/${op.key}`);
      this.outbox.push(op);
    }
    this.flush();
    this.changed();
  }

  private flush(): void {
    if (this.connected && this.outbox.length) this.ws?.send(JSON.stringify({ type: "ops", ops: this.outbox }));
  }

  select(id: string | null): void {
    this.selected = id;
    if (this.connected) this.ws?.send(JSON.stringify({ type: "select", id, by: this.id }));
  }

  save(name: string): void {
    if (this.connected) this.ws?.send(JSON.stringify({ type: "save", name, by: this.id }));
  }
}
