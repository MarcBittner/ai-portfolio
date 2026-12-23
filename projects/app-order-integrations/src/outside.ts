import { setTimeout as sleep } from "node:timers/promises";
import type pg from "pg";
import { SERVICES, type Service } from "./db.js";

export const MODES = ["working", "down", "slow", "reply_lost"] as const;
export type Mode = (typeof MODES)[number];

export interface Call {
  service: Service;
  action: string;
  orderId: number;
  email: string;
  idemKey?: string;
}

export class Refused extends Error {}

/** Stand-ins for the payment, email and push vendors, reached over HTTP like the real ones. */
export class Outside {
  modes: Record<Service, Mode> = { payments: "working", email: "working", push: "working" };

  constructor(private pool: pg.Pool, public delays = { slow: 1200, lost: 2500 }) {}

  reset() {
    for (const s of SERVICES) this.modes[s] = "working";
  }

  async receive(call: Call): Promise<{ status: number; body: object }> {
    const mode = this.modes[call.service];
    if (mode === "down") return { status: 503, body: { error: "service unavailable" } };
    if (mode === "slow") await sleep(this.delays.slow);
    if (call.service === "email" && !/^[^@\s]+@[^@\s]+\.[a-z]{2,}$/i.test(call.email)) {
      return { status: 422, body: { error: `address "${call.email}" is not valid` } };
    }
    const row = [call.service, call.action, call.orderId, call.idemKey ?? null];
    const done = await this.pool.query(
      `insert into outside_calls (service, action, order_id, idem_key, performed) values ($1,$2,$3,$4,true)
       on conflict (service, idem_key) where performed and idem_key is not null do nothing`, row);
    if (!done.rowCount) {
      await this.pool.query("insert into outside_calls (service, action, order_id, idem_key, performed) values ($1,$2,$3,$4,false)", row);
    }
    if (mode === "reply_lost") await sleep(this.delays.lost);
    return { status: 200, body: { ok: true, repeated: !done.rowCount } };
  }
}

export type Send = (call: Call) => Promise<void>;

export function httpSender(baseUrl: () => string, timeoutMs = 1800): Send {
  return async ({ service, idemKey, ...body }) => {
    let res: Response;
    try {
      res = await fetch(`${baseUrl()}/outside/${service}`, {
        method: "POST",
        headers: { "content-type": "application/json", ...(idemKey ? { "idempotency-key": idemKey } : {}) },
        body: JSON.stringify(body),
        signal: AbortSignal.timeout(timeoutMs),
      });
    } catch (e) {
      throw new Error((e as Error).name === "TimeoutError" ? `no reply in ${timeoutMs / 1000} s` : "could not connect");
    }
    if (res.ok) return;
    const detail = ((await res.json().catch(() => ({}))) as { error?: string }).error ?? "";
    const message = `${res.status} ${detail}`.trim();
    if (res.status >= 400 && res.status < 500 && res.status !== 429) throw new Refused(message);
    throw new Error(message);
  };
}
