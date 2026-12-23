import { DAY, FLOW, HOUR, dueHours, isHighRisk, payloadNote, step, ticketPayload, validate } from "./flow.js";
import { measures, trend } from "./metrics.js";
import { PEOPLE, canReadJustification, canSee, decisionBlocker, personById } from "./permissions.js";
import type { FlowRun, NewRequest, Person, SecurityRequest, View } from "./types.js";

export class Refused extends Error {
  constructor(message: string, readonly status = 409) {
    super(message);
  }
}

const MAX_REQUESTS = 200;

export class Store {
  requests: SecurityRequest[] = [];
  runs: FlowRun[] = [];
  alerts: { at: number; text: string }[] = [];
  tickets = new Map<string, { id: string; requestId: string; payload: Record<string, unknown> }>();
  ticketingDown = false;
  private nextRequest = 1001;
  private nextRun = 1;
  private offset = 0;

  constructor(private readonly clock: () => number = Date.now) {
    this.seed();
  }

  now = (): number => this.clock() + this.offset;

  reset(): void {
    this.requests = [];
    this.runs = [];
    this.alerts = [];
    this.tickets.clear();
    this.ticketingDown = false;
    this.nextRequest = 1001;
    this.nextRun = 1;
    this.offset = 0;
    this.seed();
  }

  submit(who: Person, input: NewRequest): SecurityRequest {
    if (who.group !== "Requesters" && who.group !== "Cyber Analysts") throw new Refused(`${who.group} cannot add items to this list.`, 403);
    const errors = validate(input);
    if (errors.length) throw new Refused(errors.join(" "), 422);
    if (this.requests.length >= MAX_REQUESTS) throw new Refused("The demo list is full. Press Reset demo data.");
    const now = this.now();
    const r: SecurityRequest = {
      type: input.type,
      title: input.title.trim(),
      system: input.system.trim(),
      sensitivity: input.sensitivity,
      severity: input.severity,
      days: input.type === "Incident report" ? 0 : input.days,
      justification: input.justification.trim(),
      id: `SEC-${this.nextRequest++}`,
      requester: who.id,
      department: who.department,
      highRisk: isHighRisk(input),
      status: "Waiting for analyst",
      createdAt: now,
      dueAt: now + dueHours(input) * HOUR,
      history: [{ at: now, who: who.name, what: "Submitted" }],
    };
    this.requests.unshift(r);
    this.runFlow(r);
    return r;
  }

  private runFlow(r: SecurityRequest): FlowRun {
    const [check, risk, ticket, analyst] = FLOW.actions;
    const steps = [
      step(check.name, true, "All required fields present."),
      step(risk.name, true, r.highRisk ? "High risk: the CISO also has to approve." : "Normal risk: one approval."),
    ];
    const run: FlowRun = { id: `RUN-${this.nextRun++}`, requestId: r.id, at: this.now(), status: "Succeeded", steps };
    if (this.ticketingDown) {
      steps.push(step(ticket.name, false, `Ticketing system timed out after ${ticket.retry.count} retries.`));
      run.status = "Failed";
      r.status = "Needs attention";
      this.alerts.unshift({ at: this.now(), text: `Flow ${run.id} failed for ${r.id} at "${ticket.name}". Resubmit it when ticketing is back.` });
    } else {
      const existing = this.tickets.get(r.id);
      const t = existing ?? { id: `TKT-${5000 + this.tickets.size + 1}`, requestId: r.id, payload: ticketPayload(r) };
      this.tickets.set(r.id, t);
      r.ticketId = t.id;
      r.status = "Waiting for analyst";
      steps.push(step(ticket.name, true, `${t.id} ${existing ? "already existed, not duplicated" : "created"}. ${payloadNote(r.sensitivity)}`));
      steps.push(step(analyst.name, true, `Sent to Cyber Analysts, due in ${dueHours(r)} hours.`));
    }
    this.runs.unshift(run);
    if (this.runs.length > 300) this.runs.length = 300;
    return run;
  }

  resubmit(who: Person, runId: string): FlowRun {
    this.requireSecurity(who);
    const old = this.runs.find((x) => x.id === runId);
    if (!old) throw new Refused("No such run.", 404);
    if (old.status !== "Failed") throw new Refused("Only a failed run can be resubmitted.");
    const r = this.requests.find((x) => x.id === old.requestId)!;
    old.status = "Resubmitted";
    r.history.push({ at: this.now(), who: who.name, what: `Resubmitted ${old.id}` });
    return this.runFlow(r);
  }

  decide(who: Person, id: string, approve: boolean): SecurityRequest {
    const r = this.requests.find((x) => x.id === id);
    if (!r || !canSee(who, r)) throw new Refused("No such item.", 404);
    const blocker = decisionBlocker(who, r);
    if (blocker) throw new Refused(blocker, 403);
    const now = this.now();
    r.history.push({ at: now, who: who.name, what: `${approve ? "Approved" : "Rejected"} (${r.status === "Waiting for CISO" ? "CISO" : "analyst"} step)` });
    if (approve && r.status === "Waiting for analyst" && r.highRisk && who.group !== "CISO") {
      r.status = "Waiting for CISO";
      r.dueAt = now + dueHours(r) * HOUR;
      return r;
    }
    r.status = approve ? "Approved" : "Rejected";
    r.decidedAt = now;
    if (approve && r.type !== "Incident report") r.expiresAt = now + r.days * DAY;
    return r;
  }

  setTicketing(who: Person, down: boolean): void {
    this.requireSecurity(who);
    this.ticketingDown = down;
  }

  advance(hours: number): void {
    if (!Number.isFinite(hours) || hours <= 0 || hours > 72) throw new Refused("Move forward 1 to 72 hours.", 422);
    if (this.offset > 90 * DAY) throw new Refused("The demo clock is far ahead. Press Reset demo data.");
    this.offset += hours * HOUR;
    const now = this.now();
    for (const r of this.requests) {
      if ((r.status !== "Waiting for analyst" && r.status !== "Waiting for CISO") || r.dueAt >= now) continue;
      if (!r.reminded) {
        r.reminded = true;
        r.history.push({ at: now, who: "Flow", what: "Reminder sent to the approver" });
      } else if (!r.escalated && r.status === "Waiting for analyst") {
        r.escalated = true;
        r.history.push({ at: now, who: "Flow", what: "Escalated to the CISO" });
      }
    }
  }

  view(who: Person): View {
    const now = this.now();
    const rows = this.requests.filter((r) => canSee(who, r));
    const security = who.group === "Cyber Analysts" || who.group === "CISO";
    const ids = new Set(rows.map((r) => r.id));
    return {
      me: who,
      people: PEOPLE,
      now,
      ticketingDown: this.ticketingDown,
      requests: rows.map((r) => ({
        ...r,
        justification: canReadJustification(who, r) ? r.justification : null,
        actions: decisionBlocker(who, r) ? [] : ["approve", "reject"],
      })),
      runs: security ? this.runs : null,
      alerts: security ? this.alerts : null,
      tickets: security ? [...this.tickets.values()].filter((t) => ids.has(t.requestId)).reverse() : null,
      measures: measures(rows, security ? this.runs : null, now),
      trend: trend(rows, now),
    };
  }

  private requireSecurity(who: Person): void {
    if (who.group !== "Cyber Analysts" && who.group !== "CISO") throw new Refused("Only the security team can do that.", 403);
  }

  private seed(): void {
    const rows: [string, NewRequest["type"], string, string, NewRequest["sensitivity"], NewRequest["severity"], number, number, "wait" | "ok" | "no"][] = [
      ["maya", "Policy exception", "Keep TLS 1.0 on the badge reader for now", "Badge access server", "Confidential", "Medium", 60, 30, "wait"],
      ["omar", "Access request", "Read access to the payroll export share", "Payroll file share", "Restricted", "Low", 14, 5, "wait"],
      ["maya", "Incident report", "Phishing link clicked, password was entered", "Email", "Internal", "High", 0, 2, "wait"],
      ["omar", "Policy exception", "USB drive needed for the audit hand-off", "Finance laptop", "Internal", "Low", 7, 26, "wait"],
      ["maya", "Access request", "Temporary admin on the build server", "Build server", "Internal", "Low", 21, 9 * 24, "ok"],
      ["omar", "Incident report", "Lost phone with work mail", "Mobile device", "Confidential", "Medium", 0, 12 * 24, "ok"],
      ["maya", "Policy exception", "Share a design file with an outside vendor", "SharePoint site", "Confidential", "Low", 25, 16 * 24, "ok"],
      ["omar", "Access request", "Owner rights on the finance SharePoint site", "Finance SharePoint", "Confidential", "Low", 90, 20 * 24, "no"],
      ["maya", "Incident report", "Unknown laptop seen on the lab network", "Lab network", "Internal", "Medium", 0, 27 * 24, "ok"],
      ["omar", "Access request", "Report viewer for the risk dashboard", "Risk dashboard", "Internal", "Low", 30, 34 * 24, "ok"],
    ];
    const analyst = personById("priya")!;
    const ciso = personById("lena")!;
    const base = this.offset;
    for (const [who, type, title, system, sensitivity, severity, days, hoursAgo, outcome] of rows.sort((a, b) => b[7] - a[7])) {
      this.offset = base - hoursAgo * HOUR;
      const r = this.submit(personById(who)!, {
        type,
        title,
        system,
        sensitivity,
        severity,
        days,
        justification: `Invented example. ${title}; the usual control does not fit this case yet.`,
      });
      if (outcome !== "wait") {
        this.offset += Math.min(6, hoursAgo) * HOUR;
        this.decide(analyst, r.id, outcome === "ok");
        if (r.status === "Waiting for CISO") this.decide(ciso, r.id, true);
      }
    }
    this.offset = base;
  }
}
