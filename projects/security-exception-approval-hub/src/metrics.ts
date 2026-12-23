import { DAY, HOUR } from "./flow.js";
import type { FlowRun, Measure, RequestType, SecurityRequest, View } from "./types.js";

const waiting = (r: SecurityRequest) => r.status === "Waiting for analyst" || r.status === "Waiting for CISO";

export function measures(rows: SecurityRequest[], runs: FlowRun[] | null, now: number): Measure[] {
  const decided = rows.filter((r) => r.decidedAt !== undefined);
  const avg = decided.length ? decided.reduce((s, r) => s + (r.decidedAt! - r.createdAt), 0) / decided.length / HOUR : 0;
  const expiring = rows.filter(
    (r) => r.status === "Approved" && r.expiresAt !== undefined && r.expiresAt > now && r.expiresAt - now <= 30 * DAY,
  );
  const out: Measure[] = [
    {
      name: "Open requests",
      value: String(rows.filter(waiting).length),
      dax: 'CALCULATE(COUNTROWS(Requests), Requests[Status] IN {"Waiting for analyst", "Waiting for CISO"})',
    },
    {
      name: "Past due",
      value: String(rows.filter((r) => waiting(r) && r.dueAt < now).length),
      dax: "CALCULATE([Open requests], Requests[DueAt] < NOW())",
    },
    {
      name: "Hours to decide (average)",
      value: decided.length ? avg.toFixed(1) : "none yet",
      dax: "AVERAGEX(FILTER(Requests, NOT ISBLANK(Requests[DecidedAt])), DATEDIFF(Requests[CreatedAt], Requests[DecidedAt], MINUTE) / 60)",
    },
    {
      name: "Approvals expiring in 30 days",
      value: String(expiring.length),
      dax: 'CALCULATE(COUNTROWS(Requests), Requests[Status] = "Approved", Requests[ExpiresAt] > NOW(), Requests[ExpiresAt] <= NOW() + 30)',
    },
  ];
  if (runs)
    out.push({
      name: "Failed flow runs",
      value: String(runs.filter((r) => r.status === "Failed").length),
      dax: 'CALCULATE(COUNTROWS(Runs), Runs[Status] = "Failed")',
    });
  return out;
}

export function trend(rows: SecurityRequest[], now: number): View["trend"] {
  const out: View["trend"] = [];
  for (let back = 5; back >= 0; back--) {
    const end = now - back * 7 * DAY;
    const counts: Record<RequestType, number> = { "Policy exception": 0, "Access request": 0, "Incident report": 0 };
    for (const r of rows) if (r.createdAt > end - 7 * DAY && r.createdAt <= end) counts[r.type]++;
    out.push({ week: new Date(end).toISOString().slice(5, 10), counts });
  }
  return out;
}
