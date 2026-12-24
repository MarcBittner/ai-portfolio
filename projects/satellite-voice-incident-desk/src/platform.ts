import { Sim } from "./sim.js";
import { digest, methodOf, param, request, response, serialize, statusOf, T1, type SipMessage } from "./sip.js";

export interface Fixes {
  dedupeInvites: boolean;
  longNonce: boolean;
  holdForRegister: boolean;
  orderedWebhooks: boolean;
}

export const NO_FIXES: Fixes = { dedupeInvites: false, longNonce: false, holdForRegister: false, orderedWebhooks: false };

export type Service = "app" | "sbc" | "signaling" | "push-worker" | "pstn-trunk" | "provider";

export interface Frame {
  at: number;
  from: Service;
  to: Service;
  label: string;
  raw: string;
}

export interface LogLine {
  at: number;
  service: Service;
  level: "info" | "warn" | "error";
  event: string;
  trace_id: string;
  [field: string]: unknown;
}

export class Trace {
  frames: Frame[] = [];
  logs: LogLine[] = [];
  constructor(readonly sim: Sim, readonly traceId: string) {}

  log(service: Service, event: string, fields: Record<string, unknown> = {}, level: LogLine["level"] = "info"): void {
    this.logs.push({ at: this.sim.now, level, service, event, trace_id: this.traceId, ...fields });
  }

  /** Carries a message across the satellite hop: half the round trip in each direction. */
  send(from: Service, to: Service, msg: SipMessage, rttMs: number, deliver: (m: SipMessage) => void): void {
    this.frames.push({ at: this.sim.now, from, to, label: statusOf(msg) ? msg.start.slice(8) : methodOf(msg), raw: serialize(msg) });
    this.sim.after(rttMs / 2, () => deliver(msg));
  }
}

const REALM = "voice.example";
const PASSWORD = "demo-only-secret";
const USER = "crew-204";

/** A request with RFC 3261 retransmission; INVITE stops on any response, others on a final one. */
function transact(trace: Trace, req: SipMessage, rttMs: number, server: (m: SipMessage, reply: (r: SipMessage) => void) => void,
  onResponse: (r: SipMessage) => void): void {
  let stopped = false;
  let finalSeen = false;
  const invite = methodOf(req) === "INVITE";
  const attempt = (n: number, wait: number) => {
    if (stopped) return;
    if (n > 0) trace.log("app", "sip.retransmit", { method: methodOf(req), copy: n + 1, after_ms: wait / 2 }, "warn");
    trace.send("app", "sbc", req, rttMs, (m) =>
      server(m, (r) =>
        trace.send("signaling", "app", r, rttMs, (got) => {
          const status = statusOf(got)!;
          if (invite || status >= 200) stopped = true;
          if (finalSeen) return;
          if (status >= 200) finalSeen = true;
          onResponse(got);
        })));
    if (wait < 16 * T1) trace.sim.after(wait, () => attempt(n + 1, wait * 2));
  };
  attempt(0, T1);
}

export class Registrar {
  private nonces = new Map<string, number>();
  private count = 0;
  private sent = new Map<string, SipMessage>();
  registeredAt: number | null = null;
  private waiters: (() => void)[] = [];

  constructor(private trace: Trace, private nonceTtlMs: number) {}

  onRegistered(run: () => void): void {
    this.waiters.push(run);
  }

  handle(msg: SipMessage, deliver: (r: SipMessage) => void): void {
    const earlier = this.sent.get(msg.headers["CSeq"]);
    if (earlier) return deliver(earlier);
    const reply = (r: SipMessage) => {
      this.sent.set(msg.headers["CSeq"], r);
      deliver(r);
    };
    const auth = msg.headers["Authorization"];
    const nonce = auth && param(auth, "nonce");
    const issued = nonce ? this.nonces.get(nonce) : undefined;
    const age = issued === undefined ? null : this.trace.sim.now - issued;
    const valid = !!auth && !!nonce && param(auth, "response") === digest(USER, REALM, PASSWORD, "REGISTER", `sip:${REALM}`, nonce);
    if (valid && age !== null && age <= this.nonceTtlMs) {
      this.registeredAt = this.trace.sim.now;
      this.trace.log("signaling", "register.ok", { user: USER, nonce_age_ms: age });
      reply(response(msg, 200, { Expires: "600" }));
      this.waiters.splice(0).forEach((run) => run());
      return;
    }
    const stale = valid && age !== null;
    if (stale) this.trace.log("signaling", "register.stale_nonce", { user: USER, nonce_age_ms: age, nonce_ttl_ms: this.nonceTtlMs }, "warn");
    else this.trace.log("signaling", "register.challenge", { user: USER });
    const fresh = `n${++this.count}f3a9`;
    this.nonces.set(fresh, this.trace.sim.now);
    reply(response(msg, 401, { "WWW-Authenticate": `Digest realm="${REALM}", nonce="${fresh}"${stale ? ", stale=true" : ""}` }));
  }
}

export function register(trace: Trace, registrar: Registrar, rttMs: number, done: (ok: boolean) => void): void {
  const uri = `sip:${REALM}`;
  const send = (cseq: number, auth?: string) => {
    const headers: Record<string, string> = {
      Via: `SIP/2.0/UDP handset.invalid;branch=z9hG4bK-reg${cseq}`,
      From: `<sip:${USER}@${REALM}>;tag=a1`,
      To: `<sip:${USER}@${REALM}>`,
      "Call-ID": `reg-${trace.traceId}`,
      CSeq: `${cseq} REGISTER`,
      ...(auth ? { Authorization: auth } : {}),
    };
    transact(trace, request("REGISTER", uri, headers), rttMs, (m, reply) => registrar.handle(m, reply), (r) => {
      if (statusOf(r) === 200) return done(true);
      if (cseq >= 5) {
        trace.log("app", "register.gave_up", { attempts: cseq }, "error");
        return done(false);
      }
      const nonce = param(r.headers["WWW-Authenticate"], "nonce")!;
      const hash = digest(USER, REALM, PASSWORD, "REGISTER", uri, nonce);
      send(cseq + 1, `Digest username="${USER}", realm="${REALM}", nonce="${nonce}", uri="${uri}", response="${hash}"`);
    });
  };
  send(1);
}

export function outboundCall(trace: Trace, fixes: Fixes, rttMs: number, done: (status: number) => void): void {
  const seen = new Map<string, SipMessage>();
  let legs = 0;
  const invite = request("INVITE", `sip:+15550100@${REALM}`, {
    Via: "SIP/2.0/UDP handset.invalid;branch=z9hG4bK-inv1",
    From: `<sip:${USER}@${REALM}>;tag=a1`,
    To: `<sip:+15550100@${REALM}>`,
    "Call-ID": trace.traceId,
    CSeq: "1 INVITE",
  });
  transact(trace, invite, rttMs, (m, reply) => {
    const key = `${m.headers["Call-ID"]}|${m.headers["Via"]}|${m.headers["CSeq"]}`;
    const known = seen.get(key);
    if (fixes.dedupeInvites && known) {
      trace.log("signaling", "invite.retransmission_absorbed", { resent: statusOf(known) });
      return reply(known);
    }
    const answer = (r: SipMessage) => {
      seen.set(key, r);
      reply(r);
    };
    answer(response(m, 100));
    const leg = ++legs;
    trace.log("signaling", "pstn.leg_created", { leg, dialled: "+15550100" }, leg > 1 ? "error" : "info");
    trace.send("signaling", "pstn-trunk", request("INVITE", "sip:+15550100@trunk.invalid", { "Call-ID": `${trace.traceId}-leg${leg}`, CSeq: "1 INVITE" }), 80, () => {
      trace.log("pstn-trunk", "trunk.ringing", { leg });
      answer(response(m, 180));
      trace.sim.after(3000, () => {
        trace.log("pstn-trunk", "trunk.answered", { leg, billed: true });
        answer(response(m, 200));
      });
    });
  }, (r) => {
    const status = statusOf(r)!;
    if (status >= 200) done(status);
  });
}

const PUSH_DELIVERY_MS = 900;
const APP_WAKE_MS = 1500;

export function inboundCall(trace: Trace, fixes: Fixes, rttMs: number, done: (status: number) => void): void {
  const registrar = new Registrar(trace, 60_000);
  const holdMs = fixes.holdForRegister ? 25_000 : 4000;
  let answered = false;
  const invite = request("INVITE", `sip:${USER}@${REALM}`, {
    From: "<sip:+15550111@trunk.invalid>;tag=p9",
    To: `<sip:${USER}@${REALM}>`,
    "Call-ID": trace.traceId,
    CSeq: "1 INVITE",
  });
  const finish = (status: number) => {
    if (answered) return;
    answered = true;
    trace.send("signaling", "pstn-trunk", response(invite, status), 80, () => done(status));
  };
  registrar.onRegistered(() => {
    if (answered) return trace.log("signaling", "call.missed_registration", { note: "handset registered after the caller was turned away" }, "error");
    trace.log("signaling", "call.routed", { to: USER });
    trace.send("signaling", "app", invite, rttMs, () => trace.send("app", "signaling", response(invite, 200), rttMs, () => finish(200)));
  });
  trace.send("pstn-trunk", "signaling", invite, 80, () => {
    trace.log("signaling", "call.inbound", { registered: false, hold_ms: holdMs });
    trace.log("push-worker", "push.voip_sent", { channel: "apns" });
    trace.frames.push({ at: trace.sim.now, from: "push-worker", to: "app", label: "VoIP push", raw: JSON.stringify({ channel: "apns", type: "voip", call: trace.traceId }) });
    trace.sim.after(PUSH_DELIVERY_MS + rttMs / 2, () => {
      trace.log("app", "push.received", { waking_ms: APP_WAKE_MS });
      trace.sim.after(APP_WAKE_MS, () => register(trace, registrar, rttMs, () => {}));
    });
    trace.sim.after(holdMs, () => {
      if (answered || (fixes.holdForRegister && registrar.registeredAt !== null)) return;
      trace.log("signaling", "call.hold_expired", { waited_ms: holdMs, status: 480 }, "error");
      finish(480);
    });
  });
}

export interface CallRecord {
  status: string;
  charges: number;
  history: string[];
}

const RANK: Record<string, number> = { initiated: 0, ringing: 1, answered: 2, completed: 3 };
const PROVIDER_TIMEOUT_MS = 5000;

export function statusWebhooks(trace: Trace, fixes: Fixes, done: (record: CallRecord) => void): void {
  const record: CallRecord = { status: "initiated", charges: 0, history: [] };
  const seen = new Set<string>();
  const apply = (id: string, status: string) => {
    if (fixes.orderedWebhooks) {
      if (seen.has(id)) return trace.log("signaling", "webhook.duplicate_ignored", { event_id: id, status });
      seen.add(id);
      if (RANK[status] < RANK[record.status]) return trace.log("signaling", "webhook.late_ignored", { event_id: id, status, current: record.status });
    }
    if (RANK[status] < RANK[record.status]) trace.log("signaling", "call.status_went_back", { from: record.status, to: status }, "error");
    record.status = status;
    record.history.push(status);
    if (status === "completed") {
      record.charges++;
      trace.log("signaling", "billing.charge_written", { event_id: id, charges: record.charges }, record.charges > 1 ? "error" : "info");
    }
  };
  // [sent at, event id, status, how this delivery goes]
  const plan: [number, string, string, "ok" | "503" | "slow"][] = [
    [2000, "evt-2", "ringing", "503"],
    [4000, "evt-3", "answered", "ok"],
    [9000, "evt-4", "completed", "slow"],
  ];
  const deliver = (id: string, status: string, outcome: "ok" | "503" | "slow", attempt: number) => {
    const body = `POST /webhooks/call-status\r\n\r\n${JSON.stringify({ id, call: trace.traceId, status, attempt })}`;
    trace.frames.push({ at: trace.sim.now, from: "provider", to: "signaling", label: `${status} #${attempt}`, raw: body });
    if (outcome === "503") {
      trace.log("signaling", "webhook.503", { event_id: id, status, cause: "instance restarting during a deploy" }, "warn");
      trace.sim.after(14_000, () => deliver(id, status, "ok", attempt + 1));
      return;
    }
    trace.log("signaling", "webhook.received", { event_id: id, status, attempt });
    apply(id, status);
    if (outcome === "slow") {
      trace.sim.after(PROVIDER_TIMEOUT_MS, () => {
        trace.log("provider", "webhook.timeout", { event_id: id, timeout_ms: PROVIDER_TIMEOUT_MS }, "warn");
        deliver(id, status, "ok", attempt + 1);
      });
    }
  };
  for (const [at, id, status, outcome] of plan) trace.sim.after(at, () => deliver(id, status, outcome, 1));
  trace.sim.drain();
  done(record);
}
