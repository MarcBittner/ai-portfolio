export interface LogLine {
  at: string;
  level: "info" | "warn" | "error";
  requestId: string;
  event: string;
  route?: string;
  status?: number;
  ms?: number;
  detail?: string;
}

export const LIMITS = { bookingP95Ms: 500, errorRatePct: 2 };
const WINDOW_MS = 5 * 60_000;

export function percentile(values: number[], p: number): number {
  if (!values.length) return 0;
  const sorted = [...values].sort((a, b) => a - b);
  return sorted[Math.min(sorted.length - 1, Math.ceil((p / 100) * sorted.length) - 1)];
}

export class Ops {
  readonly lines: LogLine[] = [];
  private requests: { at: number; route: string; status: number; ms: number }[] = [];

  constructor(
    private now: () => number = Date.now,
    private print: (line: string) => void = () => {},
  ) {}

  log(line: Omit<LogLine, "at">) {
    const full = { at: new Date(this.now()).toISOString(), ...line };
    this.lines.unshift(full);
    this.lines.length = Math.min(this.lines.length, 60);
    this.print(JSON.stringify(full));
  }

  record(requestId: string, route: string, status: number, ms: number) {
    this.requests.push({ at: this.now(), route, status, ms });
    if (this.requests.length > 500) this.requests.shift();
    this.log({ level: status >= 500 ? "error" : status >= 400 ? "warn" : "info", requestId, event: "request", route, status, ms });
  }

  snapshot(waiting: number) {
    const recent = this.requests.filter((r) => this.now() - r.at <= WINDOW_MS);
    const routes = [...new Set(recent.map((r) => r.route))].sort().map((route) => {
      const times = recent.filter((r) => r.route === route).map((r) => r.ms);
      return { route, count: times.length, p50: percentile(times, 50), p95: percentile(times, 95) };
    });
    const errors = recent.filter((r) => r.status >= 500).length;
    const errorRate = recent.length ? Math.round((errors / recent.length) * 1000) / 10 : 0;
    const bookingP95 = routes.find((r) => r.route === "POST /api/tours")?.p95 ?? 0;
    const alerts: { name: string; detail: string; action: string }[] = [];
    if (waiting > 0)
      alerts.push({
        name: "Tours waiting on the agent calendar",
        detail: `${waiting} booked but not yet on an agent's calendar.`,
        action: "Buyers keep their slot. Check the calendar service. Retries run every 2 seconds.",
      });
    if (bookingP95 > LIMITS.bookingP95Ms)
      alerts.push({
        name: "Booking is slow",
        detail: `95th percentile ${bookingP95} ms, limit ${LIMITS.bookingP95Ms} ms.`,
        action: "Look for calendar timeouts in the log below.",
      });
    if (errorRate > LIMITS.errorRatePct)
      alerts.push({ name: "Server errors", detail: `${errorRate}% of requests failed.`, action: "Find the request id in the log below." });
    return { requests: recent.length, errorRate, routes, alerts, lines: this.lines.slice(0, 30) };
  }
}
