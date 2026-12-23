import type { Command, Fleet, Link, Message, Mode, Unit, UnitState } from "./types";

export const RETRY_AFTER_S = 15;
export const MAX_ATTEMPTS = 3;
export const EXPIRES_AFTER_S = 60;
export const RESERVE_PCT = 10;

const idle = (): UnitState => ({ mode: "standby", kw: 0, version: 0, commandId: null });

function unit(id: string, siteId: string, kind: Unit["kind"], ratedKw: number, chargePct: number): Unit {
  return { id, siteId, kind, ratedKw, chargePct, link: "healthy", desired: idle(), reported: idle(), actual: idle() };
}

export function seed(): Fleet {
  return {
    now: 0,
    sites: [
      { id: "north", name: "North Yard cold storage", loadKw: 1340, limitKw: 1000 },
      { id: "river", name: "Riverside machine shop", loadKw: 620, limitKw: 700 },
    ],
    units: [
      unit("BAT-1", "north", "battery", 250, 76),
      unit("FW-1", "north", "flywheel", 150, 94),
      unit("BAT-2", "north", "battery", 250, 8),
      unit("BAT-3", "river", "battery", 250, 55),
      unit("FW-2", "river", "flywheel", 150, 88),
    ],
    commands: [],
    inFlight: [],
    idempotency: {},
  };
}

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

const findUnit = (f: Fleet, id: string) => {
  const u = f.units.find((x) => x.id === id);
  if (!u) throw new ApiError(404, `No unit ${id}`);
  return u;
};

export const findCommand = (f: Fleet, id: string) => {
  const c = f.commands.find((x) => x.id === id);
  if (!c) throw new ApiError(404, `No command ${id}`);
  return c;
};

const isOpen = (c: Command) => c.status === "waiting" || c.status === "no_answer";
const note = (f: Fleet, c: Command, text: string) => c.log.push({ at: f.now, text });
const describe = (mode: Mode, kw: number) => (mode === "standby" ? "standby" : `${mode} ${kw} kW`);

function publish(f: Fleet, c: Command) {
  const u = findUnit(f, c.unitId);
  c.attempts += 1;
  c.lastSentAt = f.now;
  note(f, c, `Sent to ${u.id}, attempt ${c.attempts}`);
  if (u.link === "offline") return;
  f.inFlight.push({ to: "unit", commandId: c.id, deliverAt: f.now + (u.link === "slow" ? 25 : 2) });
}

export interface SendRequest { unitId: string; mode: Mode; kw: number; expectedVersion: number }

export function send(f: Fleet, req: SendRequest, key: string): { command: Command; replayed: boolean } {
  if (!key) throw new ApiError(400, "Idempotency-Key header is required");
  const fingerprint = JSON.stringify([req.unitId, req.mode, req.kw]);
  const seen = f.idempotency[key];
  if (seen) {
    if (seen.fingerprint !== fingerprint) throw new ApiError(409, "That request key was already used for a different command");
    return { command: findCommand(f, seen.commandId), replayed: true };
  }
  const u = findUnit(f, req.unitId);
  if (!["discharge", "charge", "standby"].includes(req.mode)) throw new ApiError(422, "Unknown mode");
  const kw = req.mode === "standby" ? 0 : req.kw;
  if (req.mode !== "standby" && !(Number.isFinite(kw) && kw > 0)) throw new ApiError(422, "Power must be above 0 kW");
  if (kw > u.ratedKw) throw new ApiError(422, `${u.id} is rated for ${u.ratedKw} kW`);
  if (req.expectedVersion !== u.desired.version) {
    throw new ApiError(409, `${u.id} was changed by another command since this screen loaded. Check it and send again.`);
  }
  if (f.commands.length >= 200) throw new ApiError(429, "Command log is full. Press Reset.");

  for (const old of f.commands.filter((c) => c.unitId === u.id && isOpen(c))) {
    old.status = "superseded";
    old.reason = "A newer command replaced it";
    note(f, old, "Replaced by a newer command; it will not be retried");
  }
  const command: Command = {
    id: `CMD-${f.commands.length + 1}`,
    unitId: u.id,
    mode: req.mode,
    kw,
    version: u.desired.version + 1,
    status: "waiting",
    reason: "",
    attempts: 0,
    lastSentAt: f.now,
    expiresAt: f.now + EXPIRES_AFTER_S,
    log: [],
  };
  f.commands.push(command);
  f.idempotency[key] = { fingerprint, commandId: command.id };
  u.desired = { mode: command.mode, kw, version: command.version, commandId: command.id };
  note(f, command, `Accepted: ${describe(command.mode, kw)}, version ${command.version}`);
  publish(f, command);
  return { command, replayed: false };
}

function unitReceives(f: Fleet, c: Command) {
  const u = findUnit(f, c.unitId);
  const reply = (ok: boolean, reason: string) => {
    if (u.link === "replies_lost") return;
    f.inFlight.push({ to: "cloud", commandId: c.id, deliverAt: f.now + 2, outcome: { ok, reason, state: { ...u.actual } } });
  };
  if (c.version < u.actual.version) {
    note(f, c, `${u.id} ignored it: it already runs version ${u.actual.version}`);
    return;
  }
  if (c.version === u.actual.version) {
    note(f, c, `${u.id} got a repeat of version ${c.version}: not run again, replied again`);
    reply(true, "");
    return;
  }
  if (f.now >= c.expiresAt) return reply(false, "Arrived after it expired, so the unit did not run it");
  if (c.mode === "discharge" && u.chargePct < RESERVE_PCT) {
    note(f, c, `${u.id} refused: charge ${u.chargePct}% is below the ${RESERVE_PCT}% reserve`);
    return reply(false, `Charge ${u.chargePct}% is below the ${RESERVE_PCT}% reserve`);
  }
  u.actual = { mode: c.mode, kw: c.kw, version: c.version, commandId: c.id };
  note(f, c, `${u.id} is now running ${describe(c.mode, c.kw)}`);
  reply(true, "");
}

function cloudReceives(f: Fleet, c: Command, outcome: NonNullable<Message["outcome"]>) {
  const u = findUnit(f, c.unitId);
  if (outcome.state.version > u.reported.version) u.reported = outcome.state;
  if (!isOpen(c)) {
    note(f, c, "Late reply kept in the log; the command was already closed");
    return;
  }
  c.status = outcome.ok ? "applied" : "rejected";
  c.reason = outcome.reason;
  note(f, c, outcome.ok ? "Unit confirmed it" : `Unit rejected it: ${outcome.reason}`);
}

function expire(f: Fleet, c: Command) {
  c.status = "expired";
  c.reason = "It expired before the unit could run it";
  note(f, c, "Expired: it will not be sent again");
}

function step(f: Fleet) {
  f.now += 1;
  const due = f.inFlight.filter((m) => m.deliverAt <= f.now);
  f.inFlight = f.inFlight.filter((m) => m.deliverAt > f.now);
  for (const m of due) {
    const c = findCommand(f, m.commandId);
    if (m.to === "unit") unitReceives(f, c);
    else cloudReceives(f, c, m.outcome!);
  }
  for (const c of f.commands.filter(isOpen)) {
    if (c.status === "waiting" && f.now - c.lastSentAt >= RETRY_AFTER_S) {
      if (c.attempts < MAX_ATTEMPTS && f.now < c.expiresAt) publish(f, c);
      else {
        c.status = "no_answer";
        c.reason = `No reply after ${MAX_ATTEMPTS} attempts. The unit may or may not be running it.`;
        note(f, c, "Gave up retrying; needs a person");
      }
    }
  }
}

export function advance(f: Fleet, seconds: number) {
  for (let i = 0; i < seconds; i++) step(f);
}

/** Read the unit's own state instead of waiting for a reply. */
export function checkUnit(f: Fleet, commandId: string): Command {
  const c = findCommand(f, commandId);
  const u = findUnit(f, c.unitId);
  if (u.link === "offline") throw new ApiError(424, `${u.id} is offline, so its state cannot be read`);
  u.reported = { ...u.actual };
  if (isOpen(c)) {
    if (u.actual.version === c.version) {
      c.status = "applied";
      c.reason = "";
      note(f, c, "State read from the unit: it is running this command");
    } else {
      note(f, c, "State read from the unit: it is not running this command");
      if (f.now >= c.expiresAt) expire(f, c);
    }
  }
  return c;
}

export function setLink(f: Fleet, unitId: string, link: Link) {
  if (!["healthy", "replies_lost", "slow", "offline"].includes(link)) throw new ApiError(422, "Unknown link state");
  const u = findUnit(f, unitId);
  const was = u.link;
  u.link = link;
  if (was !== "offline" || link === "offline") return u;
  u.reported = { ...u.actual };
  const latest = f.commands.find((c) => c.id === u.desired.commandId);
  if (!latest || !isOpen(latest)) return u;
  if (u.actual.version === latest.version) checkUnit(f, latest.id);
  else if (f.now >= latest.expiresAt) expire(f, latest);
  else {
    latest.status = "waiting";
    latest.reason = "";
    latest.attempts = 0;
    note(f, latest, `${u.id} reconnected and asks for the latest wanted state only`);
    publish(f, latest);
  }
  return u;
}

export function siteTotals(f: Fleet, siteId: string) {
  const site = f.sites.find((s) => s.id === siteId)!;
  const units = f.units.filter((u) => u.siteId === siteId);
  const net = (s: UnitState) => (s.mode === "discharge" ? s.kw : s.mode === "charge" ? -s.kw : 0);
  const actualKw = units.reduce((a, u) => a + net(u.actual), 0);
  const confirmedKw = units.reduce((a, u) => a + net(u.reported), 0);
  return { meterKw: site.loadKw - actualKw, confirmedKw, actualKw, overKw: Math.max(0, site.loadKw - actualKw - site.limitKw) };
}
