import type { Answer, Group, Need, Role } from "./types.ts";

export const num = (n: number) => n.toLocaleString("en-US");
export const plural = (n: number, one: string, many = one + "s") => `${num(n)} ${n === 1 ? one : many}`;
export const list = (x: string[]) => (x.length < 2 ? x.join("") : `${x.slice(0, -1).join(", ")} and ${x[x.length - 1]}`);

export const ROLE: Record<Role, string> = { controller: "controller", login: "login hosts", compute: "compute nodes" };
export const place = (name: string) => ({ any: "anywhere", controller: "controller", login: "login hosts", compute: "compute nodes" })[name] ?? name;

const PROGRAM: Record<string, string> = { "srun-login": "srun", "srun-node": "srun", "mpi-data": "Open MPI", "mpi-control": "Open MPI" };

export function headline(a: Answer): string {
  const shut = a.needs.filter((n) => n.state !== "open");
  const hang = [...new Set(shut.map((n) => PROGRAM[n.id]).filter(Boolean))];
  if (hang.length) return `These firewall rules would hang ${list(hang)}.`;
  if (shut.length) return `These firewall rules stop ${plural(shut.length, "connection")} the cluster needs.`;
  if (a.doors.some((d) => d.strangers > 0)) return "Jobs get through these firewall rules. So do strangers.";
  if (a.doors.length) return "Jobs get through these firewall rules, with a few ports open that nothing uses.";
  return "These firewall rules hold: jobs get through and nothing else does.";
}

/** Ports as pieces of a strip from 0 to 65535. */
export const pieces = (ports: string) => ports.split(", ").filter(Boolean).map((p) => {
  const [lo, hi = lo] = p.split("-").map(Number);
  return { lo, hi };
});

export const share = (n: Need) => (n.total === 1 ? "closed" : n.open === 0 ? `none of ${num(n.total)} ports open` : `${num(n.open)} of ${num(n.total)} ports open`);

export function sayTime(iso: string): string {
  const [date, time] = iso.split("T");
  const [y, m, d] = date.split("-").map(Number);
  const day = new Date(Date.UTC(y, m - 1, d)).toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short", timeZone: "UTC" }).replace(",", "");
  return `${day}, ${time.slice(0, 5)}`;
}

/** cn001, cn002, cn003 as cn[001-003]; the form scontrol and pdsh read. */
export function folded(hosts: string[]): string {
  const out: string[] = [];
  let run: { head: string; from: string; to: string } | null = null;
  const close = () => { if (run) out.push(run.from === run.to ? run.head + run.from : `${run.head}[${run.from}-${run.to}]`); run = null; };
  for (const h of hosts) {
    const m = /^(.*?)(\d+)$/.exec(h);
    if (!m) { close(); out.push(h); continue; }
    const last = run as { head: string; from: string; to: string } | null;
    if (last && last.head === m[1] && last.to.length === m[2].length && Number(m[2]) === Number(last.to) + 1) last.to = m[2];
    else { close(); run = { head: m[1], from: m[2], to: m[2] }; }
  }
  close();
  return out.join(",");
}

/** True when the files already hold a port range. A job older than that range still sits on an old port, and squeue does not say so. */
export const early = (a: Answer) => a.added.flatMap((x) => x.lines).length < 4;

export const waits = (g: Group) => g.job !== null;

export function closing(groups: Group[]): string {
  const held = groups.filter(waits);
  if (!held.length) return "No host has to wait.";
  const last = held[held.length - 1];
  return last.at ? `The last bridge can close on ${sayTime(last.at)}.` : `The last bridge closes when job ${last.job} ends. It has no time limit.`;
}

export function runbook(a: Answer): string {
  const held = a.rollout.hosts.filter(waits), free = a.rollout.hosts.filter((g) => !waits(g));
  const steps: string[] = [];
  if (a.added.length) {
    steps.push(["Set the port ranges on every host, then run: scontrol reconfigure", ...a.added.flatMap((x) => [`   ${x.file}`, ...x.lines.map((l) => `     ${l}`)])].join("\n"));
  }
  steps.push(`Run squeue again. If a job is on it that this plan does not know, check the new list first, with slurm.conf and openmpi-mca-params.conf as they were before ${a.added.length ? "step 1" : "the port ranges were set"}`);
  steps.push("Keep the rules that are loaded now: nft list ruleset > /root/before.nft\n   To go back, run nft flush ruleset and then nft -f /root/before.nft");
  if (free.length) steps.push(`Test and load the final rules (nft -c -f, then nft -f) on ${folded(free.flatMap((g) => g.hosts))}`);
  if (held.length) {
    steps.push(`Load the rules with the bridge on ${folded(held.flatMap((g) => g.hosts))}`);
    steps.push(["Load the final rules on each of these hosts once its last old job has ended. Check with squeue first, a time limit can be extended.",
      ...held.map((g) => `   ${folded(g.hosts)}: ${g.at ? `after ${g.at.replace("T", " ")}` : "no time limit"} (job ${g.job}, ${g.name})`)].join("\n"));
  }
  return ["Default deny, order of work", "", ...steps.map((s, i) => `${i + 1}. ${s}`), ""].join("\n");
}
