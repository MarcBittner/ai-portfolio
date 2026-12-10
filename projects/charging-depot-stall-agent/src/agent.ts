import type { Alert, AlertKind } from "./detect.ts";
import { projectedSoc } from "./detect.ts";
import type { Charger } from "./fleet.ts";

export type Action = "remote-restart" | "soft-reset" | "move-vehicle" | "raise-priority" | "open-ticket" | "notify-dispatch";

export const ALLOWED: Record<AlertKind, Action[]> = {
  stalled: ["remote-restart", "open-ticket"],
  offline: ["soft-reset", "open-ticket"],
  fault: ["move-vehicle", "open-ticket"],
  "will-miss-departure": ["raise-priority", "notify-dispatch"],
};

export interface Proposal {
  alertId: string;
  action: Action;
  target: string;
  note: string;
  source: "model" | "rules";
  tier: string;
  label: string;
  rejected: string | null;
  ocpp: string[];
}

export type Chat = (system: string, user: string, visitor: string) => Promise<{ text: string; tier: string; label: string }>;

export const gatewayChat: Chat = async (system, user, visitor) => {
  const base = process.env.LLM_GATEWAY_URL;
  if (!base) throw new Error("no model configured");
  const call = () =>
    fetch(`${base.replace(/\/$/, "")}/v1/chat/completions`, {
      method: "POST",
      headers: { "content-type": "application/json", "x-visitor-id": visitor },
      body: JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: user }], max_tokens: 90, temperature: 0 }),
      signal: AbortSignal.timeout(45_000),
    });
  let res = await call();
  // 429 with retryable=true means the shared model's queue is full; without it, a visitor quota.
  for (let i = 0; i < 2 && res.status === 429 && ((await res.clone().json().catch(() => ({}))) as { retryable?: boolean }).retryable; i++) {
    await new Promise((r) => setTimeout(r, 8_000));
    res = await call();
  }
  if (!res.ok) throw new Error(res.status === 429 ? "model is busy or over its free limit" : `model gateway answered ${res.status}`);
  const d = (await res.json()) as { choices: { message: { content: string } }[]; x_tier?: string; x_label?: string };
  if (d.x_tier === "offline") throw new Error("only the offline placeholder answered");
  return { text: d.choices[0].message.content, tier: d.x_tier ?? "unknown", label: d.x_label ?? "" };
};

export function freeChargers(chargers: Charger[], site: string): string[] {
  return chargers.filter((c) => c.site === site && c.status === "Available" && !c.session && !c.commsLost).map((c) => c.id);
}

export function facts(alert: Alert, chargers: Charger[], clock: number) {
  const c = chargers.find((x) => x.id === alert.chargerId)!;
  const s = c.session;
  return {
    charger: c.id,
    problem: alert.kind,
    reason: alert.reason,
    status: c.status,
    errorCode: c.errorCode,
    powerKw: c.powerKw,
    socPct: s?.soc ?? null,
    requiredSocPct: s?.requiredSoc ?? null,
    projectedSocAtDeparture: s && c.status === "Charging" ? projectedSoc(c, clock) : null,
    minutesToDeparture: s ? s.departureMin - clock : null,
    allowedActions: ALLOWED[alert.kind],
    nearestFreeCharger: freeChargers(chargers, c.site)[0] ?? "",
  };
}

export function rulesPlan(alert: Alert, chargers: Charger[]): { action: Action; target: string; note: string } {
  const c = chargers.find((x) => x.id === alert.chargerId)!;
  const v = c.session?.vehicle ?? "the vehicle";
  switch (alert.kind) {
    case "stalled":
      return { action: "remote-restart", target: "", note: `${c.id} stopped delivering power to ${v}. Restart the session remotely; if it stalls again, open a ticket.` };
    case "offline":
      return { action: "soft-reset", target: "", note: `${c.id} stopped reporting. A soft reset usually restores the connection without unplugging ${v}.` };
    case "fault": {
      const free = freeChargers(chargers, c.site)[0];
      return free
        ? { action: "move-vehicle", target: free, note: `${c.id} reports ${c.errorCode}, which needs a technician. Move ${v} to ${free} so it still makes its departure.` }
        : { action: "open-ticket", target: "", note: `${c.id} reports ${c.errorCode} and no charger is free. Open a ticket.` };
    }
    case "will-miss-departure":
      return { action: "raise-priority", target: "", note: `${v} will leave short of the charge its route needs. Give it priority within the site power limit.` };
  }
}

export function validate(raw: string, alert: Alert, chargers: Charger[]): { ok: true; action: Action; target: string; note: string } | { ok: false; reason: string } {
  const m = raw.match(/\{[\s\S]*\}/);
  if (!m) return { ok: false, reason: "reply was not JSON" };
  let p: { action?: unknown; target?: unknown; note?: unknown };
  try {
    p = JSON.parse(m[0]);
  } catch {
    return { ok: false, reason: "reply was not JSON" };
  }
  const action = String(p.action ?? "") as Action;
  const target = String(p.target ?? "").trim();
  const note = String(p.note ?? "").trim();
  if (!ALLOWED[alert.kind].includes(action)) return { ok: false, reason: `"${action}" is not an allowed action for ${alert.kind}` };
  const c = chargers.find((x) => x.id === alert.chargerId)!;
  if (action === "move-vehicle" && !freeChargers(chargers, c.site).includes(target))
    return { ok: false, reason: `move target "${target}" is not a free charger at this site` };
  if (!note || note.length > 400) return { ok: false, reason: "note is empty or too long" };
  const named = note.match(/\b[A-Z]{3}-\d{2}\b/g) ?? [];
  const bad = named.find((id) => id !== c.id && id !== target);
  if (bad) return { ok: false, reason: `note names ${bad}, which is neither the flagged charger nor the target` };
  return { ok: true, action, target: action === "move-vehicle" ? target : "", note };
}

export function ocppFor(action: Action, c: Charger, target: string): string[] {
  const tx = `tx-${c.id}`;
  switch (action) {
    case "remote-restart":
      return [`RemoteStopTransaction ${c.id} {transactionId: ${tx}}`, `RemoteStartTransaction ${c.id} {connectorId: 1, idTag: ${c.session?.vehicle}}`];
    case "soft-reset":
      return [`Reset ${c.id} {type: Soft}`];
    case "move-vehicle":
      return [`ChangeAvailability ${c.id} {type: Inoperative}`, `yard task: move ${c.session?.vehicle} to ${target}`, `RemoteStartTransaction ${target} {connectorId: 1, idTag: ${c.session?.vehicle}}`];
    case "raise-priority":
      return [`SetChargingProfile ${c.id} {purpose: TxProfile, limit: ${c.maxKw} kW}`];
    case "open-ticket":
      return [`ticket: ${c.id} ${c.errorCode}`];
    case "notify-dispatch":
      return [`dispatch notice: ${c.session?.vehicle} will leave below route charge`];
  }
}

const SYSTEM =
  "You help an EV fleet charging operator fix one flagged charger. Choose ONE action from allowedActions. " +
  "For move-vehicle, target is nearestFreeCharger; otherwise leave target empty. Write a two-sentence note recommending it to the operator; nothing has been done yet. " +
  'Reply with JSON only: {"action":"...","target":"...","note":"..."}';

export async function propose(alert: Alert, chargers: Charger[], clock: number, chat: Chat, visitor: string): Promise<Proposal> {
  const c = chargers.find((x) => x.id === alert.chargerId)!;
  const base = rulesPlan(alert, chargers);
  const done = (p: { action: Action; target: string; note: string }, src: Proposal["source"], tier: string, label: string, rejected: string | null): Proposal =>
    ({ alertId: alert.id, ...p, source: src, tier, label, rejected, ocpp: ocppFor(p.action, c, p.target) });
  try {
    const r = await chat(SYSTEM, JSON.stringify(facts(alert, chargers, clock)), visitor);
    const v = validate(r.text, alert, chargers);
    if (v.ok) return done(v, "model", r.tier, r.label, null);
    return done(base, "rules", r.tier, r.label, `model proposal rejected: ${v.reason}`);
  } catch (e) {
    return done(base, "rules", "none", "no model answered", (e as Error).message);
  }
}

export function apply(p: Proposal, alert: Alert, chargers: Charger[], clock: number): void {
  const c = chargers.find((x) => x.id === alert.chargerId)!;
  const kind = alert.kind;
  switch (p.action) {
    case "remote-restart":
      c.status = "Charging";
      c.lastPowerMin = clock;
      c.plugInMin = clock;
      break;
    case "soft-reset":
      c.commsLost = false;
      c.heartbeatMin = clock;
      c.lastPowerMin = clock;
      c.plugInMin = clock;
      break;
    case "move-vehicle": {
      const t = chargers.find((x) => x.id === p.target)!;
      t.session = c.session;
      t.status = "Charging";
      t.lastPowerMin = clock;
      t.plugInMin = clock;
      c.session = null;
      c.ack = kind;
      break;
    }
    case "raise-priority":
      if (c.session) c.session.priority = true;
      break;
    case "open-ticket":
    case "notify-dispatch":
      c.ack = kind;
      break;
  }
}
