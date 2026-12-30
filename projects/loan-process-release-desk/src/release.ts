import { ahead, node, type Process, type Vars } from "./bpmn.js";

export type ChangeKind = "AUTOMATE_INCOME" | "SECOND_APPROVAL_LIMIT" | "ADD_FRAUD_SCREEN";
export interface Change { kind: ChangeKind; limit?: number }
export interface Waiting { id: string; at: string; vars: Vars; passed: string[] }
export type Effect = "SAME" | "PATH_CHANGES" | "MISSES_NEW_CHECK" | "STRANDED" | "MOVED";
export interface Row { id: string; effect: Effect; waitingAt: string; detail: string }

/** The candidate version: a copy of the live process with one change applied. */
export function candidate(live: Process, c: Change): Process {
  const p: Process = structuredClone(live);
  p.version += 1;
  const rewire = (from: string, to: string) => p.flows.forEach((f) => { if (f.to === from) f.to = to; });
  if (c.kind === "AUTOMATE_INCOME") {
    if (!node(p, "manualVerify")) throw new Error("the live version no longer has the manual income step");
    rewire("manualVerify", "incomeService");
    p.nodes = p.nodes.filter((n) => n.id !== "manualVerify");
    p.nodes.push({ id: "incomeService", kind: "serviceTask", name: "Verify income automatically" });
    p.flows.forEach((f) => { if (f.from === "manualVerify") f.from = "incomeService"; });
  } else if (c.kind === "SECOND_APPROVAL_LIMIT") {
    const limit = c.limit ?? 250000;
    if (!Number.isInteger(limit) || limit < 1 || limit > 10_000_000) throw new Error("limit must be a whole number from 1 to 10000000");
    p.flows.find((f) => f.id === "toSecond")!.when = `amount > ${limit}`;
  } else {
    if (node(p, "fraudScreen")) throw new Error("the live version already has the fraud screen");
    rewire("creditCheck", "fraudScreen");
    p.nodes.push({ id: "fraudScreen", kind: "serviceTask", name: "Fraud screen" });
    p.flows.push({ id: "fraudOut", from: "fraudScreen", to: "creditCheck" });
  }
  return p;
}

export function check(live: Process, cand: Process, apps: Waiting[], mapTo?: string): Row[] {
  const name = (p: Process, id: string) => node(p, id)?.name ?? id;
  if (mapTo && node(cand, mapTo)?.kind !== "userTask" && node(cand, mapTo)?.kind !== "serviceTask")
    throw new Error("waiting work can only move to a task in the new version");
  const added = cand.nodes.filter((n) => n.kind === "serviceTask" && !node(live, n.id)).map((n) => n.id);
  return apps.filter((a) => node(live, a.at)?.kind === "userTask").map((a) => {
    const waitingAt = name(live, a.at);
    if (!node(cand, a.at)) {
      return mapTo
        ? { id: a.id, waitingAt, effect: "MOVED" as const, detail: `moves to "${name(cand, mapTo)}"` }
        : { id: a.id, waitingAt, effect: "STRANDED" as const, detail: `"${waitingAt}" is not in version ${cand.version}` };
    }
    const before = ahead(live, a.at, a.vars);
    const after = ahead(cand, a.at, a.vars);
    const replaced = a.passed.some((s) => !node(cand, s));
    const missed = replaced ? [] : added.filter((s) => !after.includes(s) && !a.passed.includes(s) && a.passed.includes("creditCheck"));
    if (missed.length) return { id: a.id, waitingAt, effect: "MISSES_NEW_CHECK" as const, detail: `already past the point of "${missed.map((s) => name(cand, s)).join(", ")}": it would be funded without it` };
    if (before.join() !== after.join()) {
      const gained = after.filter((s) => !before.includes(s)).map((s) => name(cand, s));
      const lost = before.filter((s) => !after.includes(s)).map((s) => name(live, s));
      return { id: a.id, waitingAt, effect: "PATH_CHANGES" as const, detail: [gained.length ? `gains ${gained.join(", ")}` : "", lost.length ? `loses ${lost.join(", ")}` : ""].filter(Boolean).join("; ") };
    }
    return { id: a.id, waitingAt, effect: "SAME" as const, detail: "no difference ahead" };
  });
}
