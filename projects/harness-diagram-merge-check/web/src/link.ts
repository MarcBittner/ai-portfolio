import type { Doc, Edit, Op, RoomState, SeatName, Value } from "./types";

export interface Socket {
  send(data: string): void;
  close(): void;
  onmessage: ((e: { data: string }) => void) | null;
  onclose: ((e: { code: number; reason: string }) => void) | null;
}

export function makeId(length = 12): string {
  return Array.from(crypto.getRandomValues(new Uint8Array(length)), (b) => (b % 36).toString(36)).join("");
}

/** The drawing with this seat's unconfirmed edits on top. */
export function overlay(doc: Doc, pending: Op[]): Doc {
  let { nodes, wires } = doc;
  for (const op of pending) {
    if (op.kind === "set" && op.target === "wire" && wires[op.key])
      wires = { ...wires, [op.key]: { ...wires[op.key], [op.field]: op.value } };
    else if (op.kind === "set" && op.target === "node" && nodes[op.key])
      nodes = { ...nodes, [op.key]: { ...nodes[op.key], [op.field]: op.value } };
    else if (op.kind === "remove") wires = Object.fromEntries(Object.entries(wires).filter(([k]) => k !== op.key));
    else if (op.kind === "add" && !wires[op.wire.id]) wires = { ...wires, [op.wire.id]: { ...op.wire, label: "new" } };
  }
  return { ...doc, nodes, wires };
}

/** One engineer's connection: shows edits at once, keeps them until the server answers, and resends after a drop. */
export class SeatLink {
  state: RoomState | null = null;
  pending: Op[] = [];
  status: "connecting" | "live" | "offline" | "lost" = "connecting";
  notice = "";
  private socket: Socket | null = null;
  private retry: ReturnType<typeof setTimeout> | undefined;
  private failures = 0;

  constructor(
    readonly seat: SeatName,
    readonly client: string,
    private open: () => Socket,
    private changed: () => void,
  ) {}

  connect(): void {
    clearTimeout(this.retry);
    this.drop();
    this.status = "connecting";
    const socket = this.open();
    this.socket = socket;
    socket.onmessage = (e) => { if (this.socket === socket) this.receive(JSON.parse(e.data)); };
    socket.onclose = (e) => {
      if (this.socket !== socket) return;
      this.socket = null;
      this.status = "lost";
      if (e.reason) this.notice = e.reason;
      this.retry = setTimeout(() => this.connect(), Math.min(8000, 500 * 2 ** this.failures++));
      this.changed();
    };
    this.changed();
  }

  goOffline(): void {
    clearTimeout(this.retry);
    this.drop();
    this.status = "offline";
    this.changed();
  }

  edit(edit: Edit): void {
    if (!this.state) return;
    const op: Op = { ...edit, id: makeId(), base: this.state.rev };
    this.pending = [...this.pending, op];
    this.notice = "";
    if (this.status === "live") this.sendEdits([op]);
    this.changed();
  }

  select(key: string | null): void {
    if (this.status === "live") this.send({ type: "select", key });
  }

  resolve(held: string, choice: "mine" | "theirs", seen: Value): void {
    if (this.status === "live") this.send({ type: "resolve", epoch: this.state!.epoch, held, choice, seen });
  }

  forget(): void {
    this.pending = [];
    this.notice = "";
    this.changed();
  }

  private drop(): void {
    const old = this.socket;
    this.socket = null;
    old?.close();
  }

  private send(message: object): void {
    this.socket?.send(JSON.stringify(message));
  }

  private sendEdits(ops: Op[]): void {
    this.send({ type: "edits", epoch: this.state!.epoch, ops });
  }

  private receive(m: { type: string; results?: Record<string, string>; text?: string; ids?: string[] } & Partial<RoomState>): void {
    if (m.type === "state") {
      const before = this.state;
      this.state = m as unknown as RoomState;
      if (before && before.epoch !== this.state.epoch && this.pending.length) {
        this.notice = `The drawing was reset. Edits still waiting were not applied: ${this.pending.length}.`;
        this.pending = [];
      }
      if (this.status !== "live") {
        this.status = "live";
        this.failures = 0;
        // Everything unanswered goes again: the server knows each id, so a lost reply cannot apply an edit twice.
        if (this.pending.length) this.sendEdits(this.pending);
      }
    } else if (m.type === "ack") {
      const refused = Object.values(m.results!).find((r) => r.startsWith("refused"));
      if (refused) this.notice = refused.replace("refused: ", "Edit refused. ");
      this.pending = this.pending.filter((op) => !(op.id in m.results!));
    } else if (m.type === "error") {
      this.notice = m.text ?? "";
      this.pending = this.pending.filter((op) => !m.ids?.includes(op.id));
    }
    this.changed();
  }
}
