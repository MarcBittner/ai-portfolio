import { Fleet, Refused } from "./fleet";
import { advanceRollout, Rollout, startRollout } from "./rollout";

export interface Session {
  fleet: Fleet;
  rollout: Rollout | null;
}

export function newSession(): Session {
  const fleet = new Fleet();
  fleet.create("acme-analytics");
  fleet.create("globex-data");
  return { fleet, rollout: null };
}

type Args = Record<string, unknown>;

function str(args: Args, key: string): string {
  const v = args[key];
  if (typeof v !== "string" || !v) throw new Refused(`missing ${key}`, 400);
  return v;
}

export const ACTIONS: Record<string, { description: string; args: string[]; run: (s: Session, a: Args) => unknown }> = {
  create_sandbox: { description: "Create a sandbox for a tenant", args: ["tenant"], run: (s, a) => s.fleet.create(str(a, "tenant")).id },
  write_file: { description: "Write a file under /workspace/", args: ["id", "path", "content"], run: (s, a) => void s.fleet.write(str(a, "id"), str(a, "path"), str(a, "content")) },
  snapshot_sandbox: { description: "Snapshot a running sandbox", args: ["id"], run: (s, a) => s.fleet.snapshot(str(a, "id")) },
  stop_sandbox: { description: "Snapshot and stop a sandbox", args: ["id"], run: (s, a) => void s.fleet.stop(str(a, "id")) },
  resume_sandbox: { description: "Resume a stopped sandbox from its snapshot", args: ["id"], run: (s, a) => void s.fleet.resume(str(a, "id")) },
  check_egress: { description: "Test whether a sandbox may reach a host", args: ["id", "host"], run: (s, a) => s.fleet.egress(str(a, "id"), str(a, "host")) },
  inject_hang: { description: "Make a sandbox stop answering heartbeats", args: ["id"], run: (s, a) => s.fleet.hang(str(a, "id")) },
  fail_host: { description: "Lose a host and recover its sandboxes", args: ["host"], run: (s, a) => s.fleet.failHost(str(a, "host")) },
  advance_clock: {
    description: "Advance the simulated clock by 1 to 30 minutes",
    args: ["minutes"],
    run: (s, a) => {
      const n = Number(a.minutes);
      if (!Number.isInteger(n) || n < 1 || n > 30) throw new Refused("minutes must be 1 to 30", 400);
      s.fleet.tick(n);
    },
  },
  start_rollout: { description: "Run evals on an image and start a canary", args: ["image"], run: (s, a) => (s.rollout = startRollout(s.fleet, str(a, "image"))) },
  advance_rollout: {
    description: "Bake the current stage, then widen or roll back",
    args: [],
    run: (s) => {
      if (!s.rollout) throw new Refused("no rollout in progress");
      return advanceRollout(s.fleet, s.rollout);
    },
  },
};

export function act(session: Session, name: string, args: Args) {
  if (!Object.prototype.hasOwnProperty.call(ACTIONS, name)) throw new Refused(`unknown action ${name}`, 404);
  return ACTIONS[name].run(session, args);
}
