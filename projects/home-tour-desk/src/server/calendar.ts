export type CalendarMode = "healthy" | "slow" | "down";

export const TIMEOUT_MS = 800;
const BREAKER_AFTER = 3;
const BREAKER_MS = 4000;

/** Stand-in for the agent calendar service that a real site would call over the network. */
export class AgentCalendar {
  mode: CalendarMode = "healthy";
  private failures = 0;
  private openUntil = 0;
  readonly entries = new Set<string>();

  constructor(private now: () => number = Date.now) {}

  get breakerOpen() {
    return this.now() < this.openUntil;
  }

  async add(tourId: string): Promise<{ ok: boolean; reason: string }> {
    if (this.breakerOpen) return { ok: false, reason: "skipped, calendar failed repeatedly" };
    const delay = this.mode === "healthy" ? 20 : this.mode === "slow" ? 3000 : 30;
    const answered = delay <= TIMEOUT_MS;
    await new Promise((done) => setTimeout(done, Math.min(delay, TIMEOUT_MS)));
    if (!answered || this.mode === "down") {
      this.failures += 1;
      if (this.failures >= BREAKER_AFTER) this.openUntil = this.now() + BREAKER_MS;
      return { ok: false, reason: answered ? "calendar returned an error" : `no answer in ${TIMEOUT_MS} ms` };
    }
    this.failures = 0;
    this.entries.add(tourId);
    return { ok: true, reason: "added to agent calendar" };
  }

  setMode(mode: CalendarMode) {
    this.mode = mode;
    if (mode === "healthy") {
      this.failures = 0;
      this.openUntil = 0;
    }
  }
}
