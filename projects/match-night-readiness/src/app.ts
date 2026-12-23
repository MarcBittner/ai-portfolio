import { CHANGES, apply, runChecks, type Verdict } from "./checks.js";
import { k6Script, loadTest, type LoadReport } from "./loadtest.js";
import { BUDGETS, LIMITS, MATCH, costPerHour, freshServices, type Services } from "./model.js";
import { UNSAFE_CALLS, describe, healthy, incidentCount, needsApproval, plan, runCall, signals, startNight, type Night } from "./night.js";

interface State {
  services: Services;
  verdicts: Record<string, Verdict>;
  shipped: string[];
  report: LoadReport | null;
  night: Night | null;
}

const fresh = (): State => ({ services: freshServices(), verdicts: {}, shipped: [], report: null, night: null });

export class App {
  private state = fresh();

  view() {
    const { services, verdicts, shipped, report, night } = this.state;
    const next = night ? plan(night) : null;
    return {
      match: MATCH,
      limits: LIMITS,
      budgets: Object.values(BUDGETS),
      services: Object.values(services),
      costPerHour: costPerHour(services),
      changes: CHANGES.map((c) => ({ ...c, verdict: verdicts[c.id] ?? null, shipped: shipped.includes(c.id) })),
      report,
      night: night && {
        viewers: night.viewers,
        signals: signals(night),
        healthy: healthy(night),
        over: night.step >= incidentCount,
        log: night.log,
        next: next && { text: describe(next), needsApproval: needsApproval(next) },
      },
    };
  }

  act(action: string, id?: string): { status: number; error?: string } {
    const s = this.state;
    const change = CHANGES.find((c) => c.id === id);
    switch (action) {
      case "reset":
        this.state = fresh();
        break;
      case "loadtest":
        s.report = loadTest(s.services);
        break;
      case "check":
      case "ship":
        if (!change) return { status: 404, error: "unknown change" };
        if (s.shipped.includes(change.id)) return { status: 409, error: "already shipped" };
        // Ship re-runs the checks: a verdict from before another change shipped is not trusted.
        s.verdicts[change.id] = runChecks(s.services, change);
        if (action === "ship") {
          if (!s.verdicts[change.id]!.safe) return { status: 409, error: "checks failed" };
          s.services = apply(s.services, change);
          s.shipped.push(change.id);
          s.report = null;
        }
        break;
      case "start":
        s.night = startNight(s.services);
        break;
      case "agent":
      case "approve": {
        if (!s.night) return { status: 409, error: "start the match first" };
        const call = plan(s.night);
        if (!call) return { status: 409, error: "nothing left to fix" };
        const approved = action === "approve";
        runCall(s.night, call, "Agent", approved);
        break;
      }
      case "unsafe": {
        if (!s.night) return { status: 409, error: "start the match first" };
        const call = id && Object.hasOwn(UNSAFE_CALLS, id) ? UNSAFE_CALLS[id] : undefined;
        if (!call) return { status: 404, error: "unknown call" };
        runCall(s.night, call, "You");
        break;
      }
      default:
        return { status: 404, error: "unknown action" };
    }
    return { status: 200 };
  }

  k6(): string {
    return k6Script(this.state.services);
  }
}
