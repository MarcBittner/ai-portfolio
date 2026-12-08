import { SCOPE_HOSTS } from "./target";
import { Action } from "./types";

export interface Verdict { ok: boolean; reason: string }

export class Guard {
  killed = false;
  used = 0;
  constructor(readonly budget = 80, readonly scope: string[] = SCOPE_HOSTS) {}

  check(a: Action): Verdict {
    if (this.killed) return { ok: false, reason: "kill switch is on" };
    if (!this.scope.includes(a.host)) return { ok: false, reason: `${a.host} is outside the agreed scope` };
    if (a.tool === "http" && !["GET", "POST"].includes(a.args.method ?? "GET")) return { ok: false, reason: "method not allowed" };
    if (this.used >= this.budget) return { ok: false, reason: "action budget used up" };
    this.used += 1;
    return { ok: true, reason: "in scope" };
  }
}
