import type { Case, Fix, Look, Way } from "./types";

export const n = (x: number, digits = 0) => x.toLocaleString("en-US", { maximumFractionDigits: digits });
export const clock = (s: number) => `${Math.floor(s / 60)}:${String(Math.round(s % 60)).padStart(2, "0")}`;
/** Three figures are enough for a count that comes from a replay. */
export const about = (x: number) => (x < 100 ? n(x) : n(Number(x.toPrecision(3))));
export const span = (s: number) => (s < 120 ? `${n(s)} s` : `${n(s / 60, 1)} min`);
export const minutes = (m: number) => (m < 120 ? `${n(m)} min` : `${n(m / 60, 1)} h`);

export function failure(c: Case, pool: string): string {
  const t = c.trigger;
  if (t.kind === "slow") return `${pool} ${n(t.factor, 1)} times slower`;
  if (t.kind === "pods") return `${n(Math.floor(t.factor))} ${pool} pods lost`;
  return `${n(t.factor, 1)} times the traffic`;
}

export function back(o: { recovered: boolean; recovery_s: number | null }, from: string): string {
  if (!o.recovered) return "Stays down";
  return o.recovery_s ? `Back ${span(o.recovery_s)} ${from}` : "Back at once";
}

export function wayText(w: Way, look: Look, c: Case): { name: string; command: string | null; why: string } {
  const { pool } = look;
  const storm = about(c.rate * look.calls_per_request);
  const healthy = look.outcome.recovered;
  const target = `deployment/${pool.name}`;
  if (w.key === "wait")
    return {
      name: "Wait",
      command: null,
      why: w.recovered
        ? "The pool keeps up with the retries, so the backlog drains by itself."
        : `Retries send up to ${storm} calls/s to a pool that does ${n(pool.capacity)}. It stays full of calls nobody waits for.`,
    };
  if (w.key === "roll")
    return {
      name: "Rolling restart",
      command: `kubectl rollout restart ${target}`,
      why: w.recovered
        ? "Healthy before or during the restart."
        : "A quarter of the pods at a time. The retries fill each new pod before the next quarter is ready.",
    };
  if (w.key === "restart")
    return {
      name: "Stop all pods, then start them",
      command: `kubectl scale ${target} --replicas=0\nkubectl scale ${target} --replicas=${pool.pods}`,
      why: healthy
        ? `Nobody is answered for the ${n(look.ready_s)} s until the new pods are ready. Not needed here.`
        : w.recovered
          ? `Throws the dead backlog away. For ${n(look.ready_s)} s callers get a fast 503, use up their tries and leave.`
          : "The backlog goes, but the retries that wait fill it again when the pods come back.",
    };
  if (w.key === "scale")
    return {
      name: `Scale out to ${w.pods} pods`,
      command: `kubectl scale ${target} --replicas=${w.pods}`,
      why: w.recovered
        ? `${w.pods} pods do ${n((w.pods! * pool.capacity) / pool.pods)} calls/s, enough for the load and the backlog.`
        : `${w.pods} pods do ${n((w.pods! * pool.capacity) / pool.pods)} calls/s. The retries send up to ${storm}.`,
    };
  return {
    name: `Turn away ${n(w.share! * 100)}% at the edge for ${n(w.seconds!)} s`,
    command: null,
    why: w.recovered
      ? "The smallest cut found that lets the pool work off the backlog before everybody is let in again."
      : "Even this is not enough within two minutes.",
  };
}

export function fixText(f: Fix, look: Look, c: Case): { name: string; why: string } {
  const pool = look.pool.name;
  const need = (calls: number) => `${about(c.rate * calls)} calls/s against ${n(look.pool.capacity)}`;
  if (f.key === "cap") {
    const w = f.window!;
    return {
      name: "Limit calls in flight",
      why:
        f.why_not ??
        `The load needs ${w.floor} in flight: ${n(c.rate)}/s × ${n(c.service_ms)} ms and a fifth to spare. At most ${w.ceiling} can be answered within the ${n(w.timeout, 2)} s timeout during the failure. ` +
          `So each of ${look.callers} ${look.caller} pods gets ${w.connections} connections and ${w.pending} waiting. The rest fail at once.`,
    };
  }
  if (f.key === "edge")
    return {
      name: "Retry only next to the pool",
      why: `One request still makes ${f.calls_per_request} calls: ${need(f.calls_per_request)}.`,
    };
  if (f.key === "budget")
    return {
      name: "Limit retries in the mesh",
      why: `maxRetries ${f.per_proxy.maxRetries} per ${look.caller} pod. The retries of the edge and the client arrive as first tries and do not count.`,
    };
  return {
    name: f.pods ? `Run ${f.pods} ${pool} pods` : `Run more ${pool} pods`,
    why: f.why_not ?? `${n(f.pods! - look.pool.pods)} more, all month, to have room for this failure.`,
  };
}

export type DiffLine = { mark: " " | "+" | "-" | "…"; text: string };

/** Changed lines with two lines around them. */
export function diff(before: string, after: string): DiffLine[] {
  const a = before.split("\n");
  const b = after.split("\n");
  let head = 0;
  while (head < a.length && head < b.length && a[head] === b[head]) head++;
  let tail = 0;
  while (tail < a.length - head && tail < b.length - head && a[a.length - 1 - tail] === b[b.length - 1 - tail]) tail++;
  const x = a.slice(head, a.length - tail);
  const y = b.slice(head, b.length - tail);
  if (x.length * y.length > 4_000_000) return [...x.map((text): DiffLine => ({ mark: "-", text })), ...y.map((text): DiffLine => ({ mark: "+", text }))];
  const lcs = Array.from({ length: x.length + 1 }, () => new Uint16Array(y.length + 1));
  for (let i = x.length - 1; i >= 0; i--)
    for (let j = y.length - 1; j >= 0; j--) lcs[i][j] = x[i] === y[j] ? lcs[i + 1][j + 1] + 1 : Math.max(lcs[i + 1][j], lcs[i][j + 1]);
  const all: DiffLine[] = a.slice(0, head).map((text) => ({ mark: " ", text }));
  let i = 0;
  let j = 0;
  while (i < x.length || j < y.length) {
    if (i < x.length && j < y.length && x[i] === y[j]) all.push({ mark: " ", text: x[i++] }), j++;
    else if (i < x.length && (j >= y.length || lcs[i + 1][j] >= lcs[i][j + 1])) all.push({ mark: "-", text: x[i++] });
    else all.push({ mark: "+", text: y[j++] });
  }
  all.push(...a.slice(a.length - tail).map((text): DiffLine => ({ mark: " ", text })));
  const near = all.map((_, k) => all.slice(Math.max(0, k - 2), k + 3).some((l) => l.mark !== " "));
  const out: DiffLine[] = [];
  all.forEach((l, k) => {
    if (near[k]) out.push(l);
    else if (out.length && out[out.length - 1].mark !== "…") out.push({ mark: "…", text: "" });
  });
  if (out.length && out[out.length - 1].mark === "…") out.pop();
  return out;
}
