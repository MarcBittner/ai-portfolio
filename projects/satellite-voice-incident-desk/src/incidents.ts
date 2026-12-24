import { inboundCall, NO_FIXES, outboundCall, register, Registrar, statusWebhooks, Trace, type CallRecord, type Fixes, type Frame, type LogLine } from "./platform.js";
import { Sim } from "./sim.js";

export interface Outcome {
  ok: boolean;
  text: string;
}

export interface Run {
  incident: string;
  rttMs: number;
  fixes: Fixes;
  outcome: Outcome;
  finding: Finding | null;
  frames: Frame[];
  logs: LogLine[];
}

export interface Finding {
  cause: string;
  evidence: string[];
  fix: keyof Fixes;
  permanentFix: string;
  regressionTest: string;
}

export interface Incident {
  id: string;
  ticket: string;
  title: string;
  reported: string;
  fix: keyof Fixes;
  fixLabel: string;
}

export const INCIDENTS: Incident[] = [
  {
    id: "double-call", ticket: "INC-4117", title: "One call, two PSTN legs",
    reported: "Finance: crew are billed twice for one call to shore. It never happens on the office Wi-Fi.",
    fix: "dedupeInvites", fixLabel: "Absorb INVITE retransmissions by transaction",
  },
  {
    id: "register-loop", ticket: "INC-4123", title: "Handsets cannot register",
    reported: "Support: a vessel's handsets show \"connecting\" for ever. The password is correct.",
    fix: "longNonce", fixLabel: "Let a nonce live 60 s, not 1 s",
  },
  {
    id: "asleep-app", ticket: "INC-4130", title: "Incoming PSTN calls ring out",
    reported: "Crew: family members call, hear \"unavailable\", and the phone rings for nobody afterwards.",
    fix: "holdForRegister", fixLabel: "Hold the call until the pushed app registers",
  },
  {
    id: "webhooks", ticket: "INC-4138", title: "Ended calls show as ringing",
    reported: "Operations: the dashboard shows finished calls as ringing, and some are charged twice.",
    fix: "orderedWebhooks", fixLabel: "Make status webhooks idempotent and ordered",
  },
];

export const incidentById = (id: string) => INCIDENTS.find((i) => i.id === id);

export function runIncident(id: string, rttMs: number, fixes: Fixes = NO_FIXES): Run {
  if (!incidentById(id)) throw new Error(`unknown incident: ${id}`);
  const sim = new Sim();
  const trace = new Trace(sim, `call-${id}-${rttMs}`);
  let outcome: Outcome = { ok: false, text: "No final answer: the request timed out." };
  if (id === "double-call") {
    let status = 0;
    outboundCall(trace, fixes, rttMs, (s) => (status = s));
    sim.drain();
    const legs = count(trace.logs, "pstn.leg_created");
    outcome = { ok: status === 200 && legs === 1, text: `Call answered (${status}). PSTN legs opened and billed: ${legs}.` };
  } else if (id === "register-loop") {
    let ok = false;
    register(trace, new Registrar(trace, fixes.longNonce ? 60_000 : 1000), rttMs, (r) => (ok = r));
    sim.drain();
    outcome = { ok, text: ok ? "Handset registered." : "Registration failed: the handset gave up." };
  } else if (id === "asleep-app") {
    let status = 0;
    inboundCall(trace, fixes, rttMs, (s) => (status = s));
    sim.drain();
    outcome = { ok: status === 200, text: status === 200 ? "Handset woke, registered and answered." : `Caller turned away with ${status}.` };
  } else {
    let record: CallRecord = { status: "", charges: 0, history: [] };
    statusWebhooks(trace, fixes, (r) => (record = r));
    outcome = { ok: record.status === "completed" && record.charges === 1, text: `Call record ends as "${record.status}" with ${record.charges} charge(s).` };
  }
  return { incident: id, rttMs, fixes, outcome, finding: diagnose(trace.logs), frames: trace.frames, logs: trace.logs };
}

const count = (logs: LogLine[], event: string) => logs.filter((l) => l.event === event).length;

const quote = (logs: LogLine[], ...events: string[]) =>
  logs.filter((l) => events.includes(l.event)).map((l) => {
    const { at, service, event, trace_id: _t, level: _l, ...fields } = l;
    return `${at} ms ${service} ${event} ${JSON.stringify(fields)}`;
  });

/** Reads only the log lines, never which incident was chosen. */
export function diagnose(logs: LogLine[]): Finding | null {
  if (count(logs, "pstn.leg_created") > 1) {
    return {
      cause: "The round trip is longer than SIP timer T1 (500 ms), so the handset sent the INVITE again. The service treated each copy as a new call and opened another PSTN leg.",
      evidence: quote(logs, "sip.retransmit", "pstn.leg_created"),
      fix: "dedupeInvites",
      permanentFix: "Key the INVITE transaction on Call-ID, Via branch and CSeq; answer a copy with the last response sent.",
      regressionTest: "Place a call at 1200 ms round trip and assert exactly one trunk leg.",
    };
  }
  if (count(logs, "register.gave_up") > 0 && count(logs, "register.stale_nonce") > 0) {
    return {
      cause: "The digest nonce expired while the answer to it was still crossing the satellite link, so every correct password was challenged again.",
      evidence: quote(logs, "register.stale_nonce", "register.gave_up"),
      fix: "longNonce",
      permanentFix: "Give the nonce a lifetime well above the worst round trip (60 s) and keep stale=true on expiry.",
      regressionTest: "Register at 1800 ms round trip and assert a 200.",
    };
  }
  if (count(logs, "call.hold_expired") > 0) {
    return {
      cause: "Push delivery, app wake-up and a challenged REGISTER over satellite take longer than the hold timer, so the caller was rejected just before the handset arrived.",
      evidence: quote(logs, "push.voip_sent", "push.received", "call.hold_expired", "register.ok", "call.missed_registration"),
      fix: "holdForRegister",
      permanentFix: "Park the inbound call until the REGISTER arrives, with a ceiling of 25 s, instead of a fixed 4 s wait.",
      regressionTest: "Ring a sleeping handset at 1200 ms round trip and assert it answers.",
    };
  }
  if (count(logs, "call.status_went_back") > 0 || logs.filter((l) => l.event === "billing.charge_written").length > 1) {
    return {
      cause: "The telephony provider retries after a 503 or a timeout, so status events arrive late and twice. The handler applied whatever arrived last and charged on each copy. This one is not the link: it happens at any speed.",
      evidence: quote(logs, "webhook.503", "webhook.timeout", "call.status_went_back", "billing.charge_written"),
      fix: "orderedWebhooks",
      permanentFix: "Store each event id before acting on it and never move a call to an earlier status.",
      regressionTest: "Replay a late ringing and a repeated completed event; assert one charge and status completed.",
    };
  }
  return null;
}

export const SWEEP_RTTS = [80, 300, 600, 900, 1200, 1800];

export function sweep(id: string, fixes: Fixes): { rttMs: number; ok: boolean; text: string }[] {
  return SWEEP_RTTS.map((rttMs) => {
    const { outcome } = runIncident(id, rttMs, fixes);
    return { rttMs, ...outcome };
  });
}

/** A post-incident report drafted from the failing run and a replay with the fix on. */
export function report(id: string, rttMs: number): string {
  const incident = incidentById(id);
  if (!incident) throw new Error(`unknown incident: ${id}`);
  const before = runIncident(id, rttMs);
  const fixed = { ...NO_FIXES, [incident.fix]: true };
  const after = runIncident(id, rttMs, fixed);
  const head = [`# ${incident.ticket}: ${incident.title}`, "", `Reported: ${incident.reported}`, `Replayed at a ${rttMs} ms round trip.`, ""];
  if (!before.finding) return [...head, "Not reproduced at this round trip. Replay on a slower link."].join("\n");
  return [
    ...head,
    "## Impact", before.outcome.text, "",
    "## Root cause", before.finding.cause, "",
    "## Evidence", ...before.finding.evidence.map((e) => `- ${e}`), "",
    "## Permanent fix", before.finding.permanentFix, "",
    "## Verification", `With the fix on: ${after.outcome.text}`,
    ...sweep(id, fixed).map((r) => `- ${r.rttMs} ms: ${r.ok ? "pass" : "FAIL"}`), "",
    "## Follow-up", `Regression test: ${before.finding.regressionTest}`,
  ].join("\n");
}
