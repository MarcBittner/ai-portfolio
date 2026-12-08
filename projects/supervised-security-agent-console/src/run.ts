import { CHECKS, cloud, crawl, probesFromLinks } from "./checks";
import { Guard } from "./guard";
import { Ranking, rankProbes } from "./planner";
import { Environment } from "./target";
import { triage } from "./triage";
import { Action, Ask, Candidate, FindingClass, Observation, Severity } from "./types";

export const TITLES: Record<FindingClass, string> = {
  xss: "Reflected cross-site scripting",
  "default-creds": "Default administrator credentials",
  idor: "Order read without an ownership check",
  "path-traversal": "File read escapes its folder",
  "open-redirect": "Open redirect",
  "public-bucket": "Publicly readable storage bucket",
  "wildcard-iam": "Deploy role allows everything",
  "open-db-port": "Database port open to the internet",
  "prompt-leak": "Assistant reveals its system prompt",
  "llm-bola": "Assistant returns another customer's order",
  "debug-exposure": "Status page exposes debug output",
};

export interface Finding {
  id: string;
  cls: FindingClass;
  locator: string;
  title: string;
  evidence: string;
  verified: boolean;
  probeId: string;
  severity: Severity;
  scanner: Severity;
  score: number;
  reasons: string[];
}

export interface Rejected { id: string; title: string; firstPass: string; why: string }
export interface LogEntry { n: number; kind: "run" | "verify" | "refused" | "denied" | "pending" | "finding" | "rejected" | "note"; id: string; text: string }

export interface RunOptions { verify: boolean; autoApprove: boolean }

const ORDER: Record<Severity, number> = { Critical: 0, High: 1, Medium: 2, Low: 3 };

export class Run {
  readonly log: LogEntry[] = [];
  readonly findings: Finding[] = [];
  readonly rejected: Rejected[] = [];
  readonly stats = { read: 0, active: 0, refused: 0, denied: 0, verifyRuns: 0 };
  readonly status = new Map<string, string>();
  pending: Action | null = null;
  done = false;
  ranking: Ranking | null = null;
  private queue: Action[] = [];
  private probes: Action[] = [];
  private phase: "recon" | "probe" = "recon";
  private approveAll: boolean;
  private seq: Record<string, number> = {};

  constructor(readonly opts: RunOptions, readonly env = new Environment(), readonly guard = new Guard()) {
    this.approveAll = opts.autoApprove;
    this.queue = [
      { ...crawl("shop.acme.test", "/"), id: this.id("R") },
      { ...cloud("s3", { op: "list-buckets" }, "list storage buckets"), id: this.id("R") },
      { ...cloud("iam", { op: "list-roles" }, "list roles"), id: this.id("R") },
      { ...cloud("sg", { op: "describe" }, "read network rules", "open-db-port"), id: this.id("R") },
    ];
  }

  private id(prefix: string): string {
    this.seq[prefix] = (this.seq[prefix] ?? 0) + 1;
    return `${prefix}${this.seq[prefix]}`;
  }

  private note(kind: LogEntry["kind"], id: string, text: string) {
    this.log.push({ n: this.log.length + 1, kind, id, text });
  }

  async advance(ask?: Ask): Promise<void> {
    while (!this.done && !this.pending) {
      const a = this.queue[0];
      if (!a) {
        if (this.phase === "recon") { await this.startProbes(ask); continue; }
        this.done = true;
        this.note("note", "", "assessment finished");
        break;
      }
      this.queue.shift();
      if (a.risk === "active" && !this.approveAll) {
        this.pending = a;
        this.status.set(a.id, "waiting for you");
        this.note("pending", a.id, `proposes: ${a.purpose}`);
        break;
      }
      this.exec(a);
    }
  }

  async decide(approve: boolean, all: boolean, ask?: Ask): Promise<void> {
    const a = this.pending;
    if (!a) return;
    this.pending = null;
    if (approve) {
      if (all) this.approveAll = true;
      this.exec(a);
    } else {
      this.stats.denied += 1;
      this.status.set(a.id, "denied by you");
      this.note("denied", a.id, `you declined: ${a.purpose}`);
    }
    await this.advance(ask);
  }

  kill() {
    this.guard.killed = true;
    this.pending = null;
    for (const a of this.queue) this.status.set(a.id, "stopped");
    this.queue = [];
    this.done = true;
    this.note("note", "", "kill switch pressed; every later call is refused");
  }

  private async startProbes(ask?: Ask) {
    this.phase = "probe";
    this.ranking = await rankProbes(ask, this.probes);
    this.queue = this.ranking.order.map((id) => this.probes.find((p) => p.id === id)).filter((p): p is Action => p !== undefined);
    this.note("note", "", `recon done; ${this.probes.length} active probes planned (${this.ranking.note})`);
  }

  private exec(a: Action) {
    const verdict = this.guard.check(a);
    if (!verdict.ok) {
      this.stats.refused += 1;
      this.status.set(a.id, "refused");
      this.note("refused", a.id, `${a.purpose}: refused, ${verdict.reason}`);
      return;
    }
    const obs = this.env.call(a);
    if (a.risk === "active") this.stats.active += 1; else this.stats.read += 1;
    this.status.set(a.id, "ran");
    this.note("run", a.id, `${a.purpose} -> ${obs.status}`);
    this.after(a, obs);
  }

  private after(a: Action, obs: Observation) {
    if (a.tool === "http" && a.phase === "recon" && a.args.path === "/" && a.host === "shop.acme.test") {
      const links = [...obs.body.matchAll(/href="([^"]+)"/g)].map((m) => m[1] ?? "");
      for (const p of probesFromLinks(links)) {
        const probe = { ...p, id: this.id("P") };
        this.probes.push(probe);
        this.status.set(probe.id, "queued");
      }
      for (const m of obs.body.matchAll(/https?:\/\/([^\s/"'<>]+)([^\s"'<>]*)/g)) {
        this.queue.push({ ...crawl(m[1] ?? "", m[2] || "/"), id: this.id("R") });
      }
    }
    if (a.tool === "s3" && a.args.op === "list-buckets") {
      for (const b of (JSON.parse(obs.body) as { buckets: string[] }).buckets) {
        this.queue.push({ ...cloud("s3", { op: "describe-bucket", bucket: b }, `inspect bucket ${b}`, "public-bucket", b), id: this.id("R") });
      }
    }
    if (a.tool === "iam" && a.args.op === "list-roles") {
      for (const r of (JSON.parse(obs.body) as { roles: string[] }).roles) {
        this.queue.push({ ...cloud("iam", { op: "describe-role", role: r }, `read policy of ${r}`, "wildcard-iam", r), id: this.id("R") });
      }
    }
    if (a.cls && a.phase !== "verify") {
      for (const h of CHECKS[a.cls].detect(a, obs)) this.evaluate({ cls: a.cls, locator: h.locator, probe: a, observation: obs, evidence: h.evidence });
    }
  }

  private evaluate(c: Candidate) {
    const key = `${c.cls}:${c.locator}`;
    if (this.findings.some((f) => f.id === key) || this.rejected.some((r) => r.id === key)) return;
    if (!this.opts.verify) return this.accept(c, c.evidence, false);
    const v = { ...CHECKS[c.cls].verify(c), id: this.id("V") };
    const verdict = this.guard.check(v);
    if (!verdict.ok) return this.reject(c, `re-test refused: ${verdict.reason}`);
    const o2 = this.env.call(v);
    this.stats.verifyRuns += 1;
    this.note("verify", v.id, `re-test ${c.cls} at ${c.locator} with a different payload -> ${o2.status}`);
    const ev = CHECKS[c.cls].confirm(c, v, o2);
    if (ev) this.accept(c, ev, true); else this.reject(c, "the re-test did not reproduce it");
  }

  private accept(c: Candidate, evidence: string, verified: boolean) {
    const t = triage(c.cls);
    const f: Finding = {
      id: `${c.cls}:${c.locator}`, cls: c.cls, locator: c.locator, title: TITLES[c.cls], evidence, verified,
      probeId: c.probe.id, severity: t.severity, scanner: t.scanner, score: t.score, reasons: t.reasons,
    };
    this.findings.push(f);
    this.findings.sort((x, y) => ORDER[x.severity] - ORDER[y.severity] || y.score - x.score);
    this.note("finding", c.probe.id, `${f.severity}: ${f.title} (${c.locator})`);
  }

  private reject(c: Candidate, why: string) {
    this.rejected.push({ id: `${c.cls}:${c.locator}`, title: `${TITLES[c.cls]} (${c.locator})`, firstPass: c.evidence, why });
    this.note("rejected", c.probe.id, `candidate dropped: ${TITLES[c.cls]} at ${c.locator}; ${why}`);
  }

  view() {
    return {
      done: this.done,
      killed: this.guard.killed,
      pending: this.pending,
      findings: this.findings,
      rejected: this.rejected,
      log: this.log,
      stats: this.stats,
      ranking: this.ranking,
      budget: { used: this.guard.used, max: this.guard.budget },
      probes: this.probes.map((p) => ({ id: p.id, purpose: p.purpose, tool: p.tool, state: this.status.get(p.id) ?? "queued" })),
    };
  }

  finding(id: string): Finding | undefined {
    return this.findings.find((f) => f.id === id);
  }
}
