import { adopt, answered, answerQuestion, change, next, shown, start, type Device } from "./core/sync";
import type { Answer, DeviceId, Edit, Op, View } from "./core/types";

export type Entry = { id: number; who: DeviceId | "store" | "server"; text: string; tone?: "warn" | "good" };
type Kept = { sid: string; log: Entry[]; devices: Record<DeviceId, Device>; online: Record<DeviceId, boolean>; step: number };
const IDS: DeviceId[] = ["phone", "laptop"];
const uid = () => [...crypto.getRandomValues(new Uint8Array(12))].map((b) => b.toString(16).padStart(2, "0")).join("");
const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));
class Refused extends Error {}
class Unknown extends Error {}

const read = <T,>(store: Storage | undefined, key: string): T | null => { try { return JSON.parse(store?.getItem(key) ?? "null"); } catch { return null; } };
const write = (store: Storage | undefined, key: string, value: unknown) => { try { store?.setItem(key, JSON.stringify(value)); } catch { /* private mode or full: the page still works, a reload starts over */ } };

/** Runs the two devices against the real server. The rules are in core/sync.ts, this is the network around them. */
export class Runtime {
  devices: Record<DeviceId, Device> = { phone: start("phone"), laptop: start("laptop") };
  online: Record<DeviceId, boolean> = { phone: true, laptop: true };
  loseReply: Record<DeviceId, boolean> = { phone: false, laptop: false };
  trouble: Record<DeviceId, string> = { phone: "", laptop: "" };
  log: Entry[] = [];
  step = 0;
  latest: View | null = null;
  ready = false;
  problem = "";
  /** True from the press until shortly after the answer, so that a double press does not pack two boxes. */
  packing = false;
  private box: { sid: string; journal: Op[] } = { sid: uid(), journal: [] };
  private busy: Record<DeviceId, boolean> = { phone: false, laptop: false };
  private generation = 0;
  private count = 0;
  private lastTouch = Date.now();

  constructor(private notify: () => void) {}

  begin(): () => void {
    this.box = read<typeof this.box>(localStorageOr(), "household-box") ?? this.box;
    const kept = read<Kept>(sessionStorageOr(), "household-devices");
    if (kept?.sid === this.box.sid && kept.devices?.phone && kept.online) {
      this.devices = kept.devices; this.online = kept.online; this.step = kept.step; this.log = kept.log ?? [];
      this.count = Math.max(0, ...this.log.map((e) => e.id));
    }
    void this.connect();
    const timer = setInterval(() => {
      // Polling stops with the visitor, so an open but forgotten tab does not keep the server awake.
      if (document.visibilityState === "visible" && Date.now() - this.lastTouch < 120_000) void this.refresh();
    }, 5000);
    return () => clearInterval(timer);
  }

  private async connect() {
    const mine = this.generation;
    for (let n = 0; mine === this.generation; n++) {
      try {
        const view = await this.call("PUT", "", { journal: this.box.journal }); // brings a box back or finds it as it is
        if (mine !== this.generation) return;
        this.accept(view);
        this.ready = true; this.problem = ""; this.changed();
        for (const id of IDS) void this.pump(id);
        return;
      } catch (e) {
        if (mine !== this.generation) return;
        this.problem = e instanceof Refused ? "The box saved in this browser could not be read. Press Reset sample data to start again." : "The server does not answer. Trying again.";
        this.changed();
        if (e instanceof Refused) return;
        await wait(Math.min(1000 * 2 ** n, 8000));
      }
    }
  }

  private async call(method: string, path: string, body?: unknown): Promise<any> {
    const { sid, journal } = this.box; // a reset in the meantime must not send this to the new box
    const once = async (m: string, p: string, b?: unknown) => {
      const r = await fetch(`/api/box/${sid}${p}`, { method: m, signal: AbortSignal.timeout(15_000), ...(b === undefined ? {} : { body: JSON.stringify(b), headers: { "content-type": "application/json" } }) });
      const data = await r.json().catch(() => null);
      if (r.status === 404) throw new Unknown();
      if (r.status >= 400 && r.status < 500) throw new Refused(typeof data?.detail === "string" ? data.detail : "The server refused this.");
      if (!r.ok || !data) throw new Error("no answer");
      return data;
    };
    try { return await once(method, path, body); } catch (e) {
      if (!(e instanceof Unknown)) throw e;
      const rebuilt: View = await once("PUT", "", { journal });
      if (sid === this.box.sid) this.say("server", `Did not know this box. Rebuilt it from the page's journal of ${journal.length} ${journal.length === 1 ? "operation" : "operations"}.`, "good");
      return path === "" ? rebuilt : once(method, path, body);
    }
  }

  private accept(view: View, only?: DeviceId) {
    for (const id of IDS) if (this.online[id] && (!only || only === id)) this.devices[id] = adopt(this.devices[id], view);
    if (!this.latest || this.latest.epoch !== view.epoch || view.seq >= this.latest.seq) {
      this.latest = view;
      this.box = { ...this.box, journal: view.journal };
      write(localStorageOr(), "household-box", this.box);
    }
  }
  private changed() {
    write(sessionStorageOr(), "household-devices", { sid: this.box.sid, log: this.log, devices: this.devices, online: this.online, step: this.step } satisfies Kept);
    this.notify();
  }
  private say(who: Entry["who"], text: string, tone?: Entry["tone"]) { this.log = [{ id: ++this.count, who, text, tone }, ...this.log].slice(0, 40); }

  private async refresh() {
    if (!this.ready) return;
    const mine = this.generation;
    try { const v = await this.call("GET", ""); if (mine === this.generation) { this.accept(v); this.changed(); } } catch { /* the next tick or the next edit tries again */ }
  }

  name(sku: string) { return this.latest?.state.catalog[sku]?.name ?? sku; }
  private describe(op: Edit) { return op.field === "swap" ? `${this.name(op.sku)}: swap ${op.value ? "on" : "off"}` : `${this.name(op.sku)}: ${op.base} to ${op.value}`; }

  /** Sends one edit at a time. Without a reply the same edit goes out again under the same id. */
  private async pump(id: DeviceId) {
    if (this.busy[id]) return;
    this.busy[id] = true;
    const mine = this.generation;
    let again = 0;
    while (this.online[id] && mine === this.generation) {
      const { device, op } = next(this.devices[id]);
      if (!op) break;
      this.devices[id] = device;
      try {
        const { outcome, view } = await this.call("POST", "/ops", op) as { outcome: Answer; view: View };
        if (mine !== this.generation) break;
        if (!this.online[id]) { // no signal, no reply: the change goes out again under the same id
          this.say(id, `${this.describe(op)}. The signal went before the reply came.`, "warn");
          this.changed();
          break;
        }
        if (this.loseReply[id]) {
          this.loseReply[id] = false; again++;
          this.say(id, `${this.describe(op)}. The reply got lost.`, "warn");
          this.trouble[id] = "No reply. Sending the same change again.";
          this.changed();
          await wait(1200);
          continue;
        }
        const verdict = { applied: "saved", moot: "the item is no longer in the box", conflict: "changed elsewhere, asks the customer", price: "price went up, asks the customer", late: "the box had left, asks the customer", packed: "" }[outcome.kind];
        this.say(id, `${this.describe(op)}. ${again ? `Sent again under the same id: ${verdict}` : `${verdict[0]?.toUpperCase() ?? ""}${verdict.slice(1)}`}.`, outcome.kind === "applied" ? "good" : "warn");
        this.accept(view);
        this.devices[id] = answered(this.devices[id], op.op_id, outcome, view);
        this.trouble[id] = ""; again = 0;
        this.changed();
      } catch (e) {
        if (mine !== this.generation) break;
        if (e instanceof Refused) {
          this.devices[id] = { ...this.devices[id], sent: null, queue: this.devices[id].queue.filter((o) => o.op_id !== op.op_id) };
          this.trouble[id] = e.message; this.changed();
          continue;
        }
        again++;
        this.trouble[id] = "The server does not answer. Your changes wait on this device.";
        this.changed();
        await wait(Math.min(1000 * 2 ** (again - 1), 8000));
      }
    }
    if (mine === this.generation) this.busy[id] = false;
  }

  edit(id: DeviceId, sku: string, field: Edit["field"], value: number | boolean) {
    this.lastTouch = Date.now();
    this.devices[id] = change(this.devices[id], sku, field, value, uid());
    this.changed(); void this.pump(id);
  }
  answer(id: DeviceId, question: string, keepMine: boolean) {
    this.lastTouch = Date.now();
    this.devices[id] = answerQuestion(this.devices[id], question, keepMine, uid());
    if (!keepMine) this.say(id, "The customer left it as it is.");
    this.changed(); void this.pump(id);
  }
  signal(id: DeviceId, on: boolean) {
    this.lastTouch = Date.now();
    this.online[id] = on; this.trouble[id] = "";
    this.say(id, on ? "Has signal again." : "Lost its signal.", on ? undefined : "warn");
    this.changed();
    if (on) void this.pump(id).then(() => this.refresh());
  }
  dropReply(id: DeviceId) { this.lastTouch = Date.now(); this.loseReply[id] = !this.loseReply[id]; this.changed(); }

  async store(type: "price" | "stock" | "cutoff", sku?: string, value?: number): Promise<void> {
    this.lastTouch = Date.now();
    const op = (type === "cutoff" ? { type, op_id: uid(), box: this.latest?.state.box ?? 1 } : { type, op_id: uid(), sku, value }) as Op;
    const mine = this.generation;
    for (let n = 0; n < 4 && mine === this.generation; n++) {
      try {
        const { outcome, view } = await this.call("POST", "/ops", op) as { outcome: Answer; view: View };
        if (mine !== this.generation) return;
        this.accept(view); this.problem = "";
        this.say("store", type === "cutoff" ? (outcome.kind === "packed" ? `Cutoff. Box ${outcome.receipt.box} is packed and charged.` : "This box had already been packed.") : type === "price" ? `${this.name(sku!)} now costs $${(value! / 100).toFixed(2)}.` : `${this.name(sku!)}: ${value === 0 ? "sold out" : `${value} in stock`}.`);
        this.changed();
        return;
      } catch (e) {
        this.problem = e instanceof Refused ? e.message : "The server does not answer. Trying again.";
        this.changed();
        if (e instanceof Refused) return;
        await wait(1000 * 2 ** n);
      }
    }
    if (mine === this.generation) { this.problem = "The server did not answer. Please try once more."; this.changed(); }
  }
  async pack() {
    if (this.packing) return;
    const mine = this.generation;
    this.packing = true; this.changed();
    await this.store("cutoff"); await wait(1000);
    if (mine === this.generation) { this.packing = false; this.changed(); }
  }
  async forget() {
    this.lastTouch = Date.now();
    try { await this.call("DELETE", ""); this.say("server", "Threw this box out of its memory, as a restart would.", "warn"); this.changed(); await this.refresh(); } catch { this.problem = "The server did not answer. Please try once more."; this.changed(); }
  }
  async reset() {
    this.generation++;
    Object.assign(this, { devices: { phone: start("phone"), laptop: start("laptop") }, online: { phone: true, laptop: true }, loseReply: { phone: false, laptop: false },
      trouble: { phone: "", laptop: "" }, busy: { phone: false, laptop: false }, log: [], step: 0, latest: null, ready: false, problem: "", packing: false, box: { sid: uid(), journal: [] }, lastTouch: Date.now() });
    this.changed(); await this.connect();
  }

  /** The guided evening. Each step does what a customer or the store would do, through the same functions as the buttons. */
  async play(step: number) {
    if (step === 0) {
      if (this.box.journal.length || IDS.some((id) => this.devices[id].queue.length || !this.online[id])) {
        const next = this.generation + 1;
        await this.reset();
        if (next !== this.generation || !this.ready) return;
      }
      this.signal("phone", false);
      this.edit("phone", "detergent", "qty", 2); this.edit("phone", "sponges", "qty", 0);
      this.edit("laptop", "detergent", "qty", 0); this.edit("laptop", "hand", "qty", 3);
    } else if (step === 1) { this.loseReply.phone = true; this.signal("phone", true); }
    else if (step === 2) void this.store("price", "detergent", 1595).then(() => this.store("stock", "dish", 0));
    else if (step === 3) void this.pack();
    this.step = step + 1; this.changed();
  }
  waiting = (id: DeviceId) => this.devices[id].queue.length;
  state = (id: DeviceId) => shown(this.devices[id]);
}
function localStorageOr() { try { return window.localStorage; } catch { return undefined; } }
function sessionStorageOr() { try { return window.sessionStorage; } catch { return undefined; } }
