import { digest, egressAllowed, IMAGES, restoreFiles, Snapshot, takeSnapshot } from "./images";

export type State = "running" | "stopped" | "quarantined";

export interface Sandbox {
  id: string;
  tenant: string;
  image: string;
  host: string | null;
  state: State;
  idleSec: number;
  memMb: number;
  files: Record<string, string>;
  snapshot: Snapshot | null;
  restarts: number;
  hung: boolean;
}

export interface Event {
  at: number;
  sandbox: string;
  message: string;
}

export const TENANTS: Record<string, number> = { "acme-analytics": 4, "globex-data": 3 };
export const HOSTS: Record<string, number> = { "host-a": 2048, "host-b": 2048, "host-c": 2048 };
export const IDLE_STOP_SEC = 600;
export const MAX_RESTARTS = 3;

export class Refused extends Error {
  constructor(message: string, readonly status = 409) {
    super(message);
  }
}

export class Fleet {
  clock = 0;
  stable = "2026.12.1";
  canary: { image: string; percent: number } | null = null;
  sandboxes: Sandbox[] = [];
  events: Event[] = [];
  down = new Set<string>();
  private seq = 0;
  private placed = 0;
  private upSec = 0;
  private wantedSec = 0;

  log(sandbox: string, message: string): void {
    this.events.unshift({ at: this.clock, sandbox, message });
    this.events.length = Math.min(this.events.length, 60);
  }

  get(id: string): Sandbox {
    const s = this.sandboxes.find((x) => x.id === id);
    if (!s) throw new Refused(`no sandbox ${id}`, 404);
    return s;
  }

  used(host: string): number {
    return this.sandboxes.filter((s) => s.host === host && s.state === "running").reduce((n, s) => n + IMAGES[s.image].memMb, 0);
  }

  private place(memMb: number): string {
    const host = Object.keys(HOSTS)
      .filter((h) => !this.down.has(h) && HOSTS[h] - this.used(h) >= memMb)
      .sort((a, b) => this.used(a) - this.used(b))[0];
    if (!host) throw new Refused("no host has capacity");
    return host;
  }

  private checkQuota(tenant: string): void {
    const quota = TENANTS[tenant];
    if (quota === undefined) throw new Refused(`unknown tenant ${tenant}`, 400);
    const running = this.sandboxes.filter((s) => s.tenant === tenant && s.state === "running").length;
    if (running >= quota) throw new Refused(`${tenant} is at its quota of ${quota} running sandboxes`, 429);
  }

  /** Deterministic weighted choice: the canary gets exactly `percent` of every 100 placements, spread evenly. */
  private nextImage(): string {
    if (!this.canary) return this.stable;
    const n = this.placed++;
    const hit = Math.ceil(((n + 1) * this.canary.percent) / 100) > Math.ceil((n * this.canary.percent) / 100);
    return hit ? this.canary.image : this.stable;
  }

  create(tenant: string): Sandbox {
    this.checkQuota(tenant);
    if (this.sandboxes.length >= 40) throw new Refused("demo limit of 40 sandboxes reached; reset the demo", 429);
    const image = this.nextImage();
    const host = this.place(IMAGES[image].memMb);
    const s: Sandbox = { id: `sbx-${++this.seq}`, tenant, image, host, state: "running", idleSec: 0, memMb: 180, files: { ...IMAGES[image].files }, snapshot: null, restarts: 0, hung: false };
    this.sandboxes.push(s);
    this.log(s.id, `created on ${host} from ${image}, ready in ${IMAGES[image].bootMs} ms`);
    return s;
  }

  write(id: string, path: string, content: string): Sandbox {
    const s = this.get(id);
    if (s.state !== "running") throw new Refused(`${id} is ${s.state}`);
    if (!path.startsWith("/workspace/") || path.length > 120 || content.length > 500) throw new Refused("write a short file under /workspace/", 400);
    if (Object.keys(s.files).length >= 20) throw new Refused("file limit reached", 429);
    s.files[path] = content;
    s.idleSec = 0;
    return s;
  }

  snapshot(id: string): Snapshot {
    const s = this.get(id);
    if (s.state !== "running") throw new Refused(`${id} is ${s.state}`);
    s.snapshot = takeSnapshot(`snap-${++this.seq}`, id, IMAGES[s.image], s.files);
    this.log(id, `snapshot ${s.snapshot.id}, digest ${s.snapshot.digest}`);
    return s.snapshot;
  }

  stop(id: string, why = "stopped by request"): Sandbox {
    const s = this.get(id);
    if (s.state !== "running") throw new Refused(`${id} is ${s.state}`);
    this.snapshot(id);
    s.state = "stopped";
    s.host = null;
    s.files = {};
    this.log(id, why);
    return s;
  }

  resume(id: string): Sandbox {
    const s = this.get(id);
    if (s.state !== "stopped" || !s.snapshot) throw new Refused(`${id} is not stopped`);
    this.checkQuota(s.tenant);
    s.host = this.place(IMAGES[s.image].memMb);
    s.files = restoreFiles(s.snapshot);
    s.state = "running";
    s.idleSec = 0;
    s.memMb = 180;
    this.log(id, `resumed on ${s.host}, digest ${digest(s.files)} matches ${s.snapshot.id}`);
    return s;
  }

  egress(id: string, host: string): { allowed: boolean } {
    const s = this.get(id);
    const allowed = egressAllowed(IMAGES[s.image], host);
    this.log(id, `egress to ${host.slice(0, 80)} ${allowed ? "allowed" : "denied"}`);
    return { allowed };
  }

  hang(id: string): void {
    this.get(id).hung = true;
    this.log(id, "agent process stopped answering heartbeats (injected)");
  }

  failHost(host: string): void {
    if (!(host in HOSTS)) throw new Refused(`unknown host ${host}`, 400);
    this.down.add(host);
    this.log(host, "host lost");
    for (const s of this.sandboxes) if (s.host === host && s.state === "running") this.recover(s, "host lost", false);
  }

  private recover(s: Sandbox, why: string, counts = true): void {
    if (counts) s.restarts++;
    s.hung = false;
    s.memMb = 180;
    s.host = null;
    // Unsnapshotted work is gone with the process: restart from the last snapshot, else the clean image.
    s.files = s.snapshot ? restoreFiles(s.snapshot) : { ...IMAGES[s.image].files };
    if (s.restarts > MAX_RESTARTS) {
      s.state = "quarantined";
      this.log(s.id, `${why}; quarantined after ${MAX_RESTARTS} restarts`);
      return;
    }
    try {
      s.state = "stopped";
      s.host = this.place(IMAGES[s.image].memMb);
      s.state = "running";
      this.log(s.id, `${why}; restarted on ${s.host} from ${s.snapshot?.id ?? "a clean image"}`);
    } catch {
      s.snapshot ??= takeSnapshot(`snap-${++this.seq}`, s.id, IMAGES[s.image], s.files);
      this.log(s.id, `${why}; no capacity, left stopped`);
    }
  }

  tick(minutes: number): void {
    for (let m = 0; m < minutes; m++) {
      this.clock += 60;
      for (const s of this.sandboxes) {
        if (s.state !== "running") continue;
        this.wantedSec += 60;
        const image = IMAGES[s.image];
        s.memMb += image.leakMbPerMin;
        if (s.hung) this.recover(s, "missed heartbeats");
        else if (s.memMb > image.memMb) this.recover(s, `over its ${image.memMb} MB limit`);
        else {
          this.upSec += 60;
          s.idleSec += 60;
          if (s.idleSec >= IDLE_STOP_SEC) this.stop(s.id, "idle for 10 minutes: snapshotted and stopped");
        }
      }
    }
  }

  availability(): number {
    return this.wantedSec ? this.upSec / this.wantedSec : 1;
  }

  view() {
    return {
      clock: this.clock,
      stable: this.stable,
      canary: this.canary,
      availability: this.availability(),
      hosts: Object.entries(HOSTS).map(([name, capacityMb]) => ({ name, capacityMb, usedMb: this.used(name), down: this.down.has(name) })),
      tenants: Object.entries(TENANTS).map(([name, quota]) => ({ name, quota, running: this.sandboxes.filter((s) => s.tenant === name && s.state === "running").length })),
      sandboxes: this.sandboxes.map(({ files, snapshot, ...s }) => ({ ...s, files: Object.keys(files).filter((f) => f.startsWith("/workspace/")), snapshot: snapshot?.id ?? null })),
      events: this.events,
    };
  }
}
