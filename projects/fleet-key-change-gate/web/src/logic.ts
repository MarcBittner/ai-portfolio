import type { Fleet, Run, Sensor } from "./types";

export function duration(ms: number | null | undefined): string {
  if (ms === null || ms === undefined) return "none";
  if (ms < 1000) return `${Math.round(ms)} ms`;
  if (ms < 90_000) return `${(ms / 1000).toFixed(1)} s`;
  return `${Math.floor(ms / 60_000)} min ${Math.floor((ms % 60_000) / 1000)} s`;
}

export function clock(iso: string): string {
  return iso.slice(11, 19);
}

export type Look = "ok" | "refused" | "quiet" | "asleep";

/** It has moved, but its old key was used too short a time ago to count as proof. The server decides; this only words the wait. */
export const cooling = (s: Sensor): boolean =>
  s.touched && s.uses_new && !s.can_wake && s.keys.some((k) => !k.new && k.last_used_ago_ms !== null && k.last_used_ago_ms <= s.check_in_ms + 1000);

/** What a square in the fleet grid shows. */
export function look(s: Sensor): Look {
  if (s.gateway_says.startsWith("refused")) return "refused";
  if (!s.sending) return "quiet";
  return s.says === "asleep" ? "asleep" : "ok";
}

export const canAct = (f: Fleet | null, you: string): boolean =>
  !!f && f.phase !== "starting" && f.phase !== "resetting" && (f.lock === null || f.lock.holder === you);

const phases: Record<Fleet["phase"], string> = {
  starting: "The fleet is starting.",
  healthy: "Healthy.",
  "cut off": "The plan was applied as written. The old keys are gone.",
  recovering: "Recovery is running.",
  "two keys": "Every changed sensor has two valid keys. Nothing is cut off.",
  "changed safely": "The old keys are removed. The tool looks once more in a few seconds.",
  resetting: "The fleet goes back to healthy. The next run starts only when every sensor sends.",
};

/** After a run the start buttons are off, so the text says how to get them back. */
export const phaseText = (f: Fleet): string =>
  f.phase === "healthy" && !f.fresh ? "Healthy again, with new keys. Press Reset the fleet to start another run from the first keys." : phases[f.phase];

export type Action =
  | "apply-unsafe" | "codes" | "stop" | "add" | "remove" | "wake" | "give" | "reset";

/** Which buttons do something in the present phase. The server checks the same again. */
export function possible(f: Fleet): Set<Action> {
  const out = new Set<Action>(["reset"]);
  if (f.phase === "starting" || f.phase === "resetting") return new Set();
  if (!f.stopped_until) out.add("stop");
  if (f.phase === "healthy" && f.fresh) out.add("apply-unsafe").add("add");
  if (f.phase === "cut off") out.add("codes");
  if (f.phase === "two keys") out.add("remove").add("wake").add("give");
  return out;
}

export interface Hint { action?: Action; text: string; done?: boolean }

/** The next thing to press in a step of the tour, read from the live fleet and never from a timer. */
export function hint(step: number, f: Fleet | null): Hint {
  if (!f || f.phase === "starting" || f.phase === "resetting") return { text: "The fleet is getting ready. This takes a few seconds." };
  const run = f.run;
  if (step === 2) {
    if (f.phase === "cut off") {
      return run?.first_alert_ms != null
        ? { text: `The first 401 came after ${duration(run.first_reject_ms)}, the first alert after ${duration(run.first_alert_ms)}. Every service is still green.`, done: true }
        : { text: "The old keys are gone. Watch the sensors, then wait for the first alert from Prometheus." };
    }
    if (f.phase === "healthy" && f.fresh) return { action: "apply-unsafe", text: "This applies the plan to the live fleet through the calls Terraform would cause." };
    if (f.phase === "recovering") return { text: "The recovery is running already.", done: true };
    return { action: "reset", text: "The fleet has been changed before. Reset it to start from the first keys." };
  }
  if (step === 3) {
    if (f.phase === "cut off") return { action: "codes", text: "The old keys cannot be restored. A code over a second channel gives each sensor its new key, four at a time." };
    if (f.phase === "recovering") {
      if (f.stopped_until) return { text: "The gateway process is dead. The sensors spool and wait longer after each try, each at a random moment." };
      return run && !run.gateway_was_stopped
        ? { action: "stop", text: "Make it harder: kill the gateway in the middle of the recovery. Or just watch." }
        : { text: `The spools drain, oldest evidence first. Gaps open: ${f.strip.gaps_open}.` };
    }
    const last = f.last["as written"];
    if (last) return { text: `Settled. ${last.late_records} records came late. ${last.lost_records === 0 ? "None are lost." : `${last.lost_records} are lost, and the ledger names them.`}`, done: true };
    return { text: "Apply the plan first, in step 2." };
  }
  if (step === 4) {
    if (f.phase === "two keys") {
      const left = f.sensors.filter((s) => s.touched && (!s.uses_new || s.can_wake));
      if (left.length > 2) return { text: `Both keys work. Sensors take the new one at their next check-in. Not there yet: ${left.length}.` };
      if (f.refusal && left.length > 0) return { text: `Refused, and here is who is in the way: ${left.map((s) => s.name).join(" and ")}. Use the button next to each.` };
      const wait = f.sensors.filter(cooling).length;
      if (wait > 0) return { text: `${wait === 1 ? "One sensor has" : `${wait} sensors have`} moved, but the old key was used a moment ago. It has to stay unused for longer than a check-in.` };
      if (!f.refusal) return { action: "remove", text: "Try to remove the old keys. The tool asks Prometheus for the last use of each." };
      return { action: "remove", text: "All have sent with the new key, and every old key has been unused for longer than a check-in. Press again." };
    }
    if (f.phase === "changed safely") return { text: "The old keys are gone. The fleet is checked once more after twelve seconds." };
    if (f.phase === "healthy" && f.fresh) return { action: "add", text: "The first of two applies adds a second key next to the old one." };
    if (run?.kind === "two applies" && run.settled) return { text: `Done. ${run.gaps_late + run.gaps_lost === 0 ? "The ledger shows no gap." : "Look at the ledger."}`, done: true };
    if (f.phase === "healthy") return { action: "reset", text: "Start again from the first keys. The numbers of the last run stay for comparison." };
    return { text: "Wait until the recovery has settled." };
  }
  return { text: "" };
}

export interface Measure { name: string; of(r: Run): string }

export const measures: Measure[] = [
  { name: "First 401 after the apply", of: (r) => duration(r.first_reject_ms) },
  { name: "First alert from Prometheus", of: (r) => (r.first_alert_ms === null ? "none" : `${duration(r.first_alert_ms)}, ${r.alert_name}`) },
  { name: "Last sensor back", of: (r) => (r.kind === "as written" ? (r.last_back_ms === null ? "not yet" : duration(r.last_back_ms)) : "none was away") },
  { name: "Logs with a gap, late but complete", of: (r) => String(r.gaps_late) },
  { name: "Logs with evidence lost", of: (r) => String(r.gaps_lost) },
  { name: "Records late", of: (r) => r.late_records.toLocaleString("en") },
  { name: "Records lost", of: (r) => r.lost_records.toLocaleString("en") },
  { name: "Most sensors back in one second", of: (r) => (r.kind === "as written" ? String(r.peak) : "none was away") },
  { name: "Requests told to wait (429)", of: (r) => String(r.throttled) },
];

/** The part of the page that holds the result of a tour step, once there is one. */
export function spotOf(step: number, f: Fleet | null): string | null {
  if (!f) return null;
  if (step === 2 && f.phase === "cut off") return "says";
  if (step === 3 && f.phase === "healthy" && f.run?.kind === "as written" && f.run.settled) return "ledger";
  if (step === 4 && f.phase === "two keys" && f.refusal) return "refusal";
  return null;
}
