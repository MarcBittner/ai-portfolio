import type { Bet, Evidence, Hire, Place, Plan, Portfolio, Row, Skill } from "./api";

export const SKILLS: Skill[] = ["eng", "plat", "qual"];
export const SKILL: Record<Skill, string> = {
  eng: "Agent and app engineers", plat: "Platform engineers", qual: "Validation engineers",
};
export const ASKS = { continue: "Continue", transfer: "Transfer to product", scale: "Scale" };
export const DECISION = { stop: "Stop", continue: "Continue once", transfer: "Transfer to product", scale: "Scale" };
export const PROOF: Record<string, string> = {
  owner: "Owner signed", used: "Used every week", works: "Works, measured", gateway: "On the gateway", pays: "Pays for itself",
};

export function money(k: number): string {
  const sign = k <= -0.5 ? "-" : "";
  const abs = Math.abs(k);
  return abs >= 999.5 ? `${sign}$${(abs / 1000).toFixed(abs >= 99_950 ? 0 : 1)}M` : `${sign}$${Math.round(abs)}k`;
}

const month = (i: number) => `month\u00a0${i + 1}`;
export const plural = (n: number, one: string, many = one + "s") => `${n} ${n === 1 ? one : many}`;

export function place(p: Place): string {
  if (p.state === "stopped") return "stopped";
  if (p.state === "parked") return "not started, no people";
  if (p.state === "trial") return "extension only, no build slot";
  if (p.build_from! > p.start!) return `extension from ${month(p.start!)} ${p.hub}, live ${month(p.live!)} if it passes`;
  return `starts ${month(p.start!)} ${p.hub}, live ${month(p.live!)}`;
}

export type Group = "now" | "later" | "prove" | "stop";
export const GROUPS: { key: Group; title: string; says: string }[] = [
  { key: "now", title: "Start now", says: "The proof is in and the people are free." },
  { key: "later", title: "Passed, but has to wait", says: "The proof is in. The people are not free yet." },
  { key: "prove", title: "Continue once, and prove it", says: "One two-month extension with a small squad. Then this gate again." },
  { key: "stop", title: "Stop", says: "The extension is used up, or you stopped it. The squad is free for the work above." },
];

export function group(row: Row, call: Bet["call"]): Group {
  if (call === "stop" || row.state === "stopped") return "stop";
  if (call === "now") return "now";
  if (row.verdict === "continue") return "prove";
  return row.state === "now" ? "now" : "later";
}

export function headline(p: Portfolio, plan: Plan): string {
  const asks = p.bets.filter((b) => b.asks !== "continue").length;
  const passed = plan.rows.filter((r) => r.verdict === "transfer" || r.verdict === "scale");
  const now = passed.filter((r) => r.state === "now").length;
  return `${asks} of ${plural(p.bets.length, "AI bet")} ${asks === 1 ? "asks" : "ask"} to go ahead. ${passed.length} ${passed.length === 1 ? "has" : "have"} the proof. ${now} can start today.`;
}

const LACK: Record<string, string> = {
  owner: "the owner's signature", used: "weekly use", works: "a measured result", gateway: "the gateway", pays: "a running cost it can carry",
};

export function missing(row: Row): string[] {
  return row.gate.checks.filter((c) => !c.ok).map((c) => LACK[c.key]);
}

export type Cell = "" | "trial" | "build" | "held" | "live";
export function strip(row: Row, promised: boolean): Cell[] {
  return Array.from({ length: 12 }, (_, m) => {
    if (row.state === "trial") return m < 2 ? "trial" : "";
    if (row.start === null || row.live === null || row.build_from === null || m < row.start) return "";
    if (m < row.build_from) return "trial";
    const unproven = row.verdict === "continue" && !promised;
    if (m < row.live) return unproven ? "held" : "build";
    return unproven ? "" : "live";
  });
}

export function hireLine(hires: Hire[]): string {
  const best = hires[0];
  if (!best || best.gain_k <= 0) return "One more person changes nothing. Proof is what is short, not people.";
  const eng = hires.filter((h) => h.skill === "eng").every((h) => h.gain_k <= 0);
  const first = `One more ${SKILL[best.skill].toLowerCase().replace(/s$/, "")} in ${best.hub} is worth ${money(best.gain_k)} this year.`;
  return eng && best.skill !== "eng" ? `${first} One more agent and app engineer is worth nothing.` : first;
}

export function fullEvidence(e: Partial<Evidence>): Evidence {
  return {
    owner_signed: null, active_users: null, target_users: null, before: null, after: null, cases: null, on_gateway: null, ...e,
  };
}

export function minutes(p: Portfolio, plan: Plan): string {
  const name = new Map([...p.bets, ...p.services].map((x) => [x.id, x.name]));
  const calls = new Map(p.bets.map((b) => [b.id, b.call]));
  const lines = ["Gate decisions", ""];
  for (const g of GROUPS) {
    const rows = plan.rows.filter((r) => group(r, calls.get(r.id)!) === g.key);
    if (!rows.length) continue;
    lines.push(`${g.title}:`);
    for (const r of rows) {
      const why = calls.get(r.id) === "now" ? `Promised over the gate's decision (${DECISION[r.verdict].toLowerCase()}).`
        : g.key === "later" ? r.why : r.why === "Stopped by you." ? r.why : g.key === "now" ? "" : r.gate.why;
      lines.push(`- ${name.get(r.id)}: ${place(r)}. ${why}`.trim());
    }
    lines.push("");
  }
  for (const s of plan.services) lines.push(`Shared service: ${name.get(s.id)}, built once in ${s.hub} from ${month(s.start)}, ready in ${month(s.live)}.`);
  lines.push(`Counted benefit in 12 months: ${money(plan.value_k)}. Yes to everyone, people shared evenly: ${money(plan.even.value_k)}.`);
  return lines.join("\n");
}
