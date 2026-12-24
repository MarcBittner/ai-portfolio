import { ApiError, type Action, type Night, type Offline, type Option, type Send } from "./api";

const KEY = "late-cleaner-night-v1";
const MOST = 80;
interface Kept { id: string; actions: Action[] }

/**
 * Talks to the server about one night. The server forgets a night when it restarts, so the browser keeps
 * the list of actions and repeats them on a new night. The same actions give the same night.
 */
export class NightStore {
  private kept: Kept | null;

  constructor(private readonly send: Send, private readonly disk: Pick<Storage, "getItem" | "setItem">) {
    try {
      const k = JSON.parse(disk.getItem(KEY) ?? "null");
      this.kept = typeof k?.id === "string" && Array.isArray(k.actions) ? k : null;
    } catch { this.kept = null; }
  }

  private keep(k: Kept) {
    this.kept = k;
    try { this.disk.setItem(KEY, JSON.stringify(k)); } catch { /* the page still works, only a restart loses the night */ }
  }

  async open(): Promise<Night> {
    if (!this.kept) return this.fresh();
    try { return await this.send(`/api/nights/${this.kept.id}`); }
    catch (e) { if (e instanceof ApiError && e.status === 404) return this.again(); throw e; }
  }

  async fresh(): Promise<Night> {
    const n = await this.send("/api/nights", {});
    this.keep({ id: n.id, actions: [] });
    return n;
  }

  /** A new night with the same actions. A refusal the first time is a refusal again, so it is skipped. */
  private async again(): Promise<Night> {
    const actions = this.kept!.actions.length <= MOST ? this.kept!.actions : [];
    let n = await this.send("/api/nights", {});
    for (const a of actions) {
      try { n = await this.send(`/api/nights/${n.id}/${a.what}`, a.body); }
      catch (e) { if (!(e instanceof ApiError) || e.status < 400 || e.status >= 500) throw e; }
    }
    this.keep({ id: n.id, actions });
    return n;
  }

  async act(what: string, body: Record<string, unknown> = {}): Promise<Night> {
    if (!this.kept) await this.fresh();
    const go = () => this.send(`/api/nights/${this.kept!.id}/${what}`, body);
    let n: Night;
    try { n = await go(); }
    catch (e) {
      if (!(e instanceof ApiError) || e.status !== 404 || !e.message.includes("no longer on the server")) throw e;
      await this.again();
      n = await go();
    }
    this.keep({ id: this.kept!.id, actions: [...this.kept!.actions, { what, body }] });
    return n;
  }
}

const VAN = "late-cleaner-van-v1";

/** What a van without signal had on its phone. It has to survive a reload, or its deliveries are lost. */
export function readVan(disk: Pick<Storage, "getItem">): Offline | null {
  try {
    const k = JSON.parse(disk.getItem(VAN) ?? "null");
    return typeof k?.van === "string" && Array.isArray(k.steps) && Array.isArray(k.queue) ? k : null;
  } catch { return null; }
}

export function keepVan(disk: Pick<Storage, "setItem">, off: Offline | null) {
  try { disk.setItem(VAN, JSON.stringify(off)); } catch { /* the phone still works until the page is closed */ }
}

export const minutes = (s: string) => { const [h, m] = s.split(":").map(Number); return h * 60 + m; };

export function late(from: string, to: string): string {
  const d = minutes(to) - minutes(from);
  const h = Math.floor(d / 60), m = d % 60;
  return [h ? `${h} h` : "", m ? `${m} min` : ""].filter(Boolean).join(" ");
}

export function headline(n: Night): string {
  const l = n.partners.filter((p) => p.late);
  if (!l.length) return "No bags are late. The vans can leave on time.";
  const waits = n.orders.filter((o) => o.late).length;
  const who = l.map((p) => minutes(p.ready) > minutes(p.promised) ? `${p.name} is ${late(p.promised, p.ready)} late` : `${p.name} is ready after the vans leave`).join(" and ");
  return `${who}. ${waits} of tonight's ${n.orders.length} orders wait for ${l.length > 1 ? "their" : "its"} bags.`;
}

/** What the customer reads on the phone, from the route that was sent to the vans. */
export function customerMessage(n: Night, code: string): string {
  const o = n.orders.find((x) => x.code === code);
  if (!o) return "";
  const rest = o.bags.filter((b) => b.place !== "customer").length;
  if (o.delivered_at) return `Delivered at ${o.delivered_at}.${rest ? ` ${rest} ${rest === 1 ? "bag follows" : "bags follow"} tomorrow.` : ""}`;
  if (o.evening === "tomorrow") return o.moved_by === "customer" ? "You asked us to come tomorrow. See you then."
    : `Sorry. ${o.late ? "Your order is not all back from the cleaner in time" : `Our vans run late tonight and cannot reach you by ${o.to}`}. We come tomorrow between ${o.from} and ${o.to}.`;
  const s = n.steps.find((x) => x.order === code);
  if (!s) return `We come tonight between ${o.from} and ${o.to}.`;
  const lateBags = o.bags.filter((b) => b.late).map((b) => b.what.toLowerCase()).join(", ");
  return `We come tonight at about ${s.clock}.${s.part ? ` Still at the cleaner: ${lateBags}. That follows tomorrow.` : ""}`;
}

/** What an option does and what it costs, in words. */
export function why(o: Option, all: Option[], leaves: number): string {
  const cost = [o.moved.length && `${o.moved.length} ${o.moved.length === 1 ? "order moves" : "orders move"} to tomorrow`,
    o.partial.length && `${o.partial.length} ${o.partial.length === 1 ? "customer gets" : "customers get"} only the ready bags`].filter(Boolean).join(" and ");
  const loads = Object.values(o.vans).map((v) => v.filter((s) => s.kind === "load"));
  const reason = all.length === 1 ? "No bags are late, so the vans just go."
    : o.key === "go" ? "The vans keep the early windows, but the late bags stay behind."
      : o.key === "hold" ? `Every bag is on board${o.moved.length ? ", but the wait uses up the early windows" : ""}.`
        : loads.some((l) => l.length > 1) ? "A van serves the early windows first, drives back once for the late bags, then serves the rest."
          : loads.some((l) => l[0]?.at > leaves) ? "The late bags are fetched by waiting at the hub before the first stop."
            : "No van can fetch the late bags and still keep the windows.";
  return `${reason} ${cost ? `Cost: ${cost}.` : "Every order goes out in full."}${o.complete ? "" : " There are too many routes to try them all, so these are the best ones found."}`;
}
