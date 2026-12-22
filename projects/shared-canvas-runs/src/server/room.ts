import type { Graph } from "../shared/graph.ts";
import { applyOp, starterGraph, type Op } from "../shared/ops.ts";
import { AssetStore, assetKeys, runFlow, type NodeRun, type RunTotals } from "./engine.ts";
import { mockProvider, type Asset, type Provider } from "./models.ts";

export type NodeView = NodeRun & { stale: boolean };
export type Peer = { id: string; name: string; selected: string | null };
export type Snapshot = {
  seq: number;
  graph: Graph;
  runs: Record<string, NodeView>;
  assets: Record<string, Asset>;
  totals: RunTotals | null;
  running: boolean;
  peers: Peer[];
  log: string[];
};

/* One room object owns the canvas and puts every edit in a single order; clients only ever hold copies of it. */
export class Room {
  graph: Graph = starterGraph();
  private seq = 0;
  private runs: Record<string, NodeRun> = {};
  private totals: RunTotals | null = null;
  private running = false;
  private log: string[] = [];
  private store = new AssetStore();
  peers = new Map<string, Peer>();
  private listeners = new Set<(s: Snapshot) => void>();
  touched = Date.now();

  constructor(private provider: Provider = mockProvider) {}

  subscribe(fn: (s: Snapshot) => void) {
    this.listeners.add(fn);
    return () => void this.listeners.delete(fn);
  }

  get idle() {
    return this.listeners.size === 0 && !this.running;
  }

  private emit() {
    this.seq++;
    this.touched = Date.now();
    const s = this.snapshot();
    for (const fn of this.listeners) fn(s);
  }

  private note(line: string) {
    this.log = [line, ...this.log].slice(0, 8);
  }

  snapshot(): Snapshot {
    const keys = assetKeys(this.graph);
    const runs: Record<string, NodeView> = {};
    const assets: Record<string, Asset> = {};
    for (const n of this.graph.nodes) {
      const run = this.runs[n.id];
      if (!run) continue;
      runs[n.id] = { ...run, stale: !!run.assetKey && run.assetKey !== keys.get(n.id) };
      const asset = run.assetKey && this.store.get(run.assetKey);
      if (asset) assets[asset.key] = asset;
    }
    return { seq: this.seq, graph: this.graph, runs, assets, totals: this.totals, running: this.running, peers: [...this.peers.values()], log: this.log };
  }

  apply(op: Op, who: string) {
    this.graph = applyOp(this.graph, op);
    if (op.type === "edit") this.note(`${who} edited ${op.id}`);
    else if (op.type !== "move") this.note(`${who}: ${op.type}`);
    this.emit();
  }

  join(peer: Peer) {
    this.peers.set(peer.id, peer);
    this.emit();
  }

  leave(id: string) {
    if (this.peers.delete(id)) this.emit();
  }

  select(id: string, selected: string | null) {
    const p = this.peers.get(id);
    if (!p) return;
    this.peers.set(id, { ...p, selected });
    this.emit();
  }

  reset(who: string) {
    this.graph = starterGraph();
    this.runs = {};
    this.totals = null;
    this.store = new AssetStore();
    this.note(`${who} reset the canvas`);
    this.emit();
  }

  async run(who: string): Promise<boolean> {
    if (this.running) return false;
    this.running = true;
    this.totals = null;
    this.runs = {};
    this.note(`${who} started a run`);
    try {
      this.totals = await runFlow(this.graph, this.store, this.provider, (id, run) => {
        this.runs[id] = run;
        this.emit();
      });
    } finally {
      this.running = false;
      this.emit();
    }
    return true;
  }
}

export class Rooms {
  private rooms = new Map<string, Room>();
  constructor(private limit = 60) {}
  get(id: string): Room {
    let room = this.rooms.get(id);
    if (!room) {
      if (this.rooms.size >= this.limit) {
        const oldest = [...this.rooms].filter(([, r]) => r.idle).sort((a, b) => a[1].touched - b[1].touched)[0];
        if (!oldest) throw new Error("Too many canvases are open. Try again shortly.");
        this.rooms.delete(oldest[0]);
      }
      this.rooms.set(id, (room = new Room()));
    }
    return room;
  }
}
