import { mulberry32, sleep } from "./util.ts";

export interface Client { id: string; name: string; phone: string; zip: string; petIds: string[]; balance: number; balanceNote: string }
export interface Pet { id: string; clientId: string; name: string; species: "dog" | "cat"; breed: string; age: number; due?: string; meds: string[] }
export interface Slot { id: string; iso: string; day: string; time: string; vet: string; taken: boolean }
export interface Appt { id: string; key: string; clientId: string; petId: string; slotId: string; reason: string; status: "booked" | "cancelled" }
export interface Refill { id: string; petId: string; med: string; status: "pending-vet-review" }
export type Flavor = "rest" | "legacy";
export type Mode = "ok" | "slow" | "down";

export const CLINIC = { name: "Maple Ridge Animal Hospital", today: "Mon 11 Jan 2027", er: "Bayview Emergency Vet, 410 Harbor Rd", onCall: "+1 415 555 0100" };

export class PmsError extends Error {
  code: string;
  constructor(code: string, message: string) {
    super(message);
    this.code = code;
  }
}

const TIMES = ["9:00", "9:30", "10:00", "11:00", "14:00", "15:30", "16:30"];
const DAYS: Array<[string, string]> = [["0111", "Mon 11 Jan"], ["0112", "Tue 12 Jan"], ["0113", "Wed 13 Jan"], ["0114", "Thu 14 Jan"], ["0115", "Fri 15 Jan"], ["0118", "Mon 18 Jan"], ["0119", "Tue 19 Jan"]];
const FORCE_FREE = new Set(["s-0111-1400", "s-0111-1530", "s-0112-0900", "s-0112-1000", "s-0113-0930", "s-0114-1100"]);
const FORCE_TAKEN = new Set(["s-0112-0930", "s-0113-1100", "s-0114-1400"]);

function slotId(d: string, t: string): string {
  return `s-${d}-${t.replace(":", "").padStart(4, "0")}`;
}

export interface SlotQuery { sameDay?: boolean; fromDay?: string; part?: "am" | "pm" | null; skip?: string[] }

export function filterSlots(all: Slot[], opts: SlotQuery): Slot[] {
  let s = all.filter((x) => !x.taken);
  s = opts.sameDay ? s.filter((x) => x.day.startsWith("Mon 11")) : s.filter((x) => !x.day.startsWith("Mon 11"));
  if (opts.fromDay) s = s.filter((x) => x.day.toLowerCase().startsWith(opts.fromDay!.toLowerCase().slice(0, 3)));
  if (opts.part === "am") s = s.filter((x) => Number(x.time.split(":")[0]) < 12);
  if (opts.part === "pm") s = s.filter((x) => Number(x.time.split(":")[0]) >= 12);
  if (opts.skip?.length) s = s.filter((x) => !opts.skip!.includes(x.id));
  return s;
}

export class Store {
  clients = new Map<string, Client>();
  pets = new Map<string, Pet>();
  slots: Slot[] = [];
  appts: Appt[] = [];
  refills: Refill[] = [];
  byKey = new Map<string, Appt>();
  seq = 1000;

  constructor() {
    const c: Client[] = [
      { id: "c1", name: "Maria Alvarez", phone: "+14155550142", zip: "94110", petIds: ["p1", "p2"], balance: 84.5, balanceNote: "Biscuit dental cleaning, 28 Dec" },
      { id: "c2", name: "Dev Patel", phone: "+14155550177", zip: "94107", petIds: ["p3"], balance: 0, balanceNote: "" },
      { id: "c3", name: "Hannah Brooks", phone: "+16285550111", zip: "94117", petIds: ["p4"], balance: 32, balanceNote: "Mochi recheck, 4 Jan" },
      { id: "c4", name: "Tom Reyes", phone: "+16285550190", zip: "94131", petIds: ["p5"], balance: 0, balanceNote: "" },
    ];
    const p: Pet[] = [
      { id: "p1", clientId: "c1", name: "Biscuit", species: "dog", breed: "Labrador", age: 7, due: "rabies booster due 20 Jan", meds: [] },
      { id: "p2", clientId: "c1", name: "Nori", species: "cat", breed: "domestic shorthair", age: 3, meds: [] },
      { id: "p3", clientId: "c2", name: "Juno", species: "dog", breed: "beagle", age: 1, due: "second puppy vaccines due", meds: [] },
      { id: "p4", clientId: "c3", name: "Mochi", species: "cat", breed: "ragdoll", age: 11, meds: ["Mirtazapine 15 mg"] },
      { id: "p5", clientId: "c4", name: "Duke", species: "dog", breed: "boxer", age: 5, due: "annual exam due", meds: ["Carprofen 75 mg"] },
    ];
    for (const x of c) this.clients.set(x.id, x);
    for (const x of p) this.pets.set(x.id, x);
    const rng = mulberry32(20270111);
    for (const [d, label] of DAYS) {
      TIMES.forEach((t, i) => {
        const id = slotId(d, t);
        if (d === "0111" && i < 4) return;
        const taken = FORCE_TAKEN.has(id) || (!FORCE_FREE.has(id) && rng() < 0.4);
        this.slots.push({ id, iso: `2027-${d.slice(0, 2)}-${d.slice(2)}T${t.padStart(5, "0")}:00-08:00`, day: label, time: t, vet: i % 2 === 0 ? "Dr. Okafor" : "Dr. Lindqvist", taken });
      });
    }
    this.insertAppt("seed-1", "c2", "p3", "s-0113-1100", "puppy vaccines");
    this.insertAppt("seed-2", "c1", "p2", "s-0114-1400", "dental recheck");
  }

  insertAppt(key: string, clientId: string, petId: string, slotIdv: string, reason: string): Appt {
    const prior = this.byKey.get(key);
    if (prior) return prior;
    const slot = this.slots.find((s) => s.id === slotIdv);
    if (!slot) throw new PmsError("not_found", "no such slot");
    if (slot.taken && !key.startsWith("seed-")) throw new PmsError("slot_taken", `${slot.day} ${slot.time} is no longer free`);
    slot.taken = true;
    const a: Appt = { id: `a${++this.seq}`, key, clientId, petId, slotId: slotIdv, reason, status: "booked" };
    this.appts.push(a);
    this.byKey.set(key, a);
    return a;
  }

  addClient(name: string, phone: string, petName: string, species: "dog" | "cat"): Client {
    const n = ++this.seq;
    const pet: Pet = { id: `p${n}`, clientId: `c${n}`, name: petName, species, breed: "unknown", age: 0, meds: [] };
    const c: Client = { id: `c${n}`, name, phone, zip: "", petIds: [pet.id], balance: 0, balanceNote: "" };
    this.clients.set(c.id, c);
    this.pets.set(pet.id, pet);
    return c;
  }

  clientByPhone(phone: string): Client | undefined {
    return [...this.clients.values()].find((x) => x.phone === phone);
  }

  slotOf(a: Appt): Slot {
    return this.slots.find((s) => s.id === a.slotId)!;
  }
}

function legacyDate(s: Slot): string {
  return s.iso.slice(0, 10).replace(/-/g, "") + " " + s.iso.slice(11, 13) + s.iso.slice(14, 16);
}

export interface Wire { op: string; flavor: Flavor; request: unknown; response: unknown; ms: number; ok: boolean }

export class Pms {
  store: Store;
  mode: Mode = "ok";
  flavor: Flavor = "rest";
  calls = 0;
  lastWire?: Wire;
  rng = mulberry32(7);
  constructor(store: Store) {
    this.store = store;
  }

  private async io<T>(op: string, request: unknown, exec: () => unknown, decode: (w: any) => T): Promise<T> {
    const t0 = performance.now();
    this.calls++;
    if (this.mode === "down") {
      await sleep(20);
      this.lastWire = { op, flavor: this.flavor, request, response: { error: "connect ECONNREFUSED pms.internal:443" }, ms: performance.now() - t0, ok: false };
      throw new PmsError("pms_unavailable", "connection refused");
    }
    if (this.mode === "slow") {
      await sleep(700);
      this.lastWire = { op, flavor: this.flavor, request, response: { error: "no response within 700 ms" }, ms: performance.now() - t0, ok: false };
      throw new PmsError("pms_timeout", "no response within 700 ms");
    }
    await sleep(40 + Math.floor(this.rng() * 70));
    let response: unknown;
    try {
      response = exec();
    } catch (e) {
      if (e instanceof PmsError) {
        response = this.flavor === "rest" ? { error: { code: e.code, message: e.message } } : { RESULT: "ERR", CODE: e.code.toUpperCase(), TEXT: e.message };
        this.lastWire = { op, flavor: this.flavor, request, response, ms: performance.now() - t0, ok: false };
      }
      throw e;
    }
    this.lastWire = { op, flavor: this.flavor, request, response, ms: performance.now() - t0, ok: true };
    return decode(response);
  }

  lookupByPhone(phone: string): Promise<Client | undefined> {
    const rest = this.flavor === "rest";
    const req = rest ? { filter: { phone } } : { CMD: "FIND_OWNER", TEL: phone.replace("+1", "") };
    return this.io("lookupByPhone", req, () => {
      const c = this.store.clientByPhone(phone);
      if (rest) return { data: c ? { id: c.id, name: c.name, pets: c.petIds } : null };
      return c ? { RESULT: "OK", OWNER_NO: c.id.toUpperCase(), OWNER_NM: c.name.toUpperCase(), PET_NOS: c.petIds.join(",") } : { RESULT: "OK" };
    }, (w) => {
      const id = rest ? w.data?.id : w.OWNER_NO?.toLowerCase();
      return id ? this.store.clients.get(id) : undefined;
    });
  }

  openSlots(opts: SlotQuery): Promise<Slot[]> {
    const rest = this.flavor === "rest";
    const req = rest ? { query: { status: "open", ...opts } } : { CMD: "LIST_OPEN", DAY: opts.fromDay ?? "ANY", SAMEDAY: opts.sameDay ? "Y" : "N" };
    return this.io("openSlots", req, () => {
      const s = filterSlots(this.store.slots, opts).slice(0, 6);
      return rest
        ? { data: { slots: s.map((x) => ({ id: x.id, startsAt: x.iso, provider: x.vet })) } }
        : { RESULT: "OK", APPT_SLOTS: s.map((x) => ({ SLOT_ID: x.id, SLOT_DT: legacyDate(x), DOC: x.vet.replace("Dr. ", "").toUpperCase() })) };
    }, (w) => {
      const raw: Array<{ id: string }> = rest ? w.data.slots : w.APPT_SLOTS.map((x: any) => ({ id: x.SLOT_ID }));
      return raw.map((r) => this.store.slots.find((x) => x.id === r.id)!);
    });
  }

  book(a: { key: string; clientId: string; petId: string; slotId: string; reason: string }): Promise<Appt> {
    const rest = this.flavor === "rest";
    const req = rest
      ? { idempotencyKey: a.key, clientId: a.clientId, patientId: a.petId, slotId: a.slotId, reason: a.reason }
      : { CMD: "BOOK", REQ_REF: a.key, OWNER_NO: a.clientId.toUpperCase(), PET_NO: a.petId.toUpperCase(), SLOT_ID: a.slotId, VISIT_TYPE: a.reason.toUpperCase() };
    return this.io("book", req, () => {
      const x = this.store.insertAppt(a.key, a.clientId, a.petId, a.slotId, a.reason);
      return rest ? { data: { appointmentId: x.id, status: "booked" } } : { RESULT: "OK", APPT_NO: x.id.toUpperCase() };
    }, (w) => this.store.appts.find((x) => x.id === (rest ? w.data.appointmentId : String(w.APPT_NO).toLowerCase()))!);
  }

  registerClient(name: string, phone: string, petName: string, species: "dog" | "cat"): Promise<Client> {
    return this.io("registerClient", { name, phone, patient: { name: petName, species } }, () => ({ data: { id: this.store.addClient(name, phone, petName, species).id } }),
      (w) => this.store.clients.get(w.data.id)!);
  }

  appointmentsFor(clientId: string): Promise<Appt[]> {
    return this.io("appointments", { clientId }, () => ({ data: this.store.appts.filter((x) => x.clientId === clientId && x.status === "booked").map((x) => x.id) }),
      (w) => this.store.appts.filter((x) => w.data.includes(x.id)));
  }

  cancel(apptId: string): Promise<Appt> {
    return this.io("cancel", { appointmentId: apptId }, () => {
      const a = this.store.appts.find((x) => x.id === apptId);
      if (!a) throw new PmsError("not_found", "no such appointment");
      a.status = "cancelled";
      this.store.slotOf(a).taken = false;
      return { data: { appointmentId: a.id, status: "cancelled" } };
    }, () => this.store.appts.find((x) => x.id === apptId)!);
  }

  requestRefill(petId: string, med: string): Promise<Refill> {
    return this.io("refill", { patientId: petId, medication: med }, () => {
      const r: Refill = { id: `r${++this.store.seq}`, petId, med, status: "pending-vet-review" };
      this.store.refills.push(r);
      return { data: { id: r.id } };
    }, (w) => this.store.refills.find((x) => x.id === w.data.id)!);
  }
}

export class Breaker {
  state: "closed" | "open" | "half-open" = "closed";
  fails = 0;
  openedAt = 0;
  threshold = 2;
  cooldownMs = 4000;
  trips = 0;

  async run<T>(fn: () => Promise<T>): Promise<T> {
    if (this.state === "open") {
      if (Date.now() - this.openedAt < this.cooldownMs) throw new PmsError("circuit_open", "circuit open: not calling the practice system");
      this.state = "half-open";
    }
    try {
      const r = await fn();
      this.fails = 0;
      this.state = "closed";
      return r;
    } catch (e) {
      if (e instanceof PmsError && (e.code === "pms_unavailable" || e.code === "pms_timeout")) {
        this.fails++;
        const was: string = this.state;
        if (was === "half-open" || this.fails >= this.threshold) {
          this.trips++;
          this.state = "open";
          this.openedAt = Date.now();
        }
      }
      throw e;
    }
  }

  reset(): void {
    this.state = "closed";
    this.fails = 0;
  }
}

export function isDown(e: unknown): boolean {
  return e instanceof PmsError && ["pms_unavailable", "pms_timeout", "circuit_open"].includes(e.code);
}
