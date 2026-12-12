import type { Brief, Measure, Pr } from "./types.js";

const PR_ID = /PR-\d+/g;
const NUMBER = /\d+(?:\.\d+)?/g;
const CLAIM_WORDS = /\b(saves?|saved|saving|faster|speed(?:s|ed)?[- ]?up)\b/i;
const MAX_LEN = 320;

export interface Facts {
  numbers: Set<string>;
  pr_ids: Set<string>;
  mine: Set<string>;
}

type Evidence = { fast: Pr[]; fixes: Pr[]; untested: Pr[] };

function evidence(prs: Pr[], m: Measure): Evidence {
  const assisted = prs.filter((p) => p.uid === m.uid && p.assisted);
  return {
    fast: [...assisted].sort((a, b) => a.cycle_h - b.cycle_h).slice(0, 2),
    fixes: assisted.filter((p) => p.fix_h > 0).slice(0, 2),
    untested: assisted.filter((p) => !p.tests_added).slice(0, 2),
  };
}

export function facts(prs: Pr[], m: Measure): Facts {
  const ev = evidence(prs, m);
  const numbers = new Set<string>(["1"]);
  for (const [k, v] of Object.entries(m)) {
    if (typeof v === "number" && k !== "uid") numbers.add(String(Math.abs(v)));
  }
  for (const x of m.adjusted_ci_pct ?? []) numbers.add(String(Math.abs(x)));
  const ids = new Set([...ev.fast, ...ev.fixes, ...ev.untested].map((p) => p.id));
  return { numbers, pr_ids: ids, mine: new Set(prs.filter((p) => p.uid === m.uid).map((p) => p.id)) };
}

const cite = (ps: Pr[]) => ps.map((p) => p.id).join(", ");

export function rulesBrief(prs: Pr[], m: Measure, name: string): Brief {
  const ev = evidence(prs, m);
  const v = m.verdict;
  if (v === "TOO_LITTLE") {
    return {
      strength: `${name} has ${m.n} PRs in the window, ${m.n_assisted} assisted and ${m.n_plain} plain.`,
      growth: "Too few PRs in one arm to say whether the agent helps. No claim made.",
      ask: "What have you tried with the agent so far, and what would you want to try next?",
      cites: [],
    };
  }
  const [lo, hi] = m.adjusted_ci_pct!;
  let strength: string;
  if (v === "SAVES") {
    strength =
      `Assisted PRs take a median ${m.median_assisted_h} h against ${m.median_plain_h} h plain: ` +
      `a ${m.adjusted_saving_pct}% saving after counting follow-up fixes (interval ${lo} to ${hi}%). ` +
      `Fastest assisted: ${cite(ev.fast)}.`;
  } else if (v === "REWORK_OFFSET") {
    strength =
      `Assisted PRs merge ${m.raw_saving_pct}% faster, but ${m.fix_rate_assisted_pct}% need a ` +
      `follow-up fix against ${m.fix_rate_plain_pct}% plain, so the net saving is ` +
      `${m.adjusted_saving_pct}%. Fixes: ${cite(ev.fixes)}.`;
  } else {
    strength =
      `No clear difference: assisted median ${m.median_assisted_h} h, plain ${m.median_plain_h} h, ` +
      `net ${m.adjusted_saving_pct}% (interval ${lo} to ${hi}%). Fastest assisted: ${cite(ev.fast)}.`;
  }
  const growth = growthText(m, ev);
  const ask = {
    SAVES: "Which tasks gave you the saving, and could a teammate copy the way you prompt?",
    REWORK_OFFSET: "Where do the follow-up fixes come from: the prompt, the review or the tests?",
    NO_CHANGE: "Which kinds of task did you reach for the agent on, and was it the right ones?",
  }[v];
  const cites = [...new Set(`${strength} ${growth}`.match(PR_ID) ?? [])].sort();
  return { strength, growth, ask, cites };
}

function growthText(m: Measure, ev: Evidence): string {
  const parts: string[] = [];
  if (m.tests_dropping) {
    parts.push(
      `Tests are added on ${m.tests_assisted_pct}% of assisted PRs against ${m.tests_plain_pct}% of ` +
        `plain ones. Untested: ${cite(ev.untested)}.`,
    );
  }
  if (!m.claim_holds) {
    parts.push(
      `Self-reported estimate is ${m.claimed_pct}%; measured is ${m.adjusted_saving_pct}%. ` +
        "Talk through the gap before it goes into planning.",
    );
  }
  return parts.join(" ") || "Nothing to correct on the measured numbers.";
}

export function validate(
  reply: unknown,
  f: Facts,
  verdict: string,
): { out: Brief | null; problems: string[] } {
  if (typeof reply !== "object" || reply === null || Array.isArray(reply)) {
    return { out: null, problems: ["reply is not a JSON object"] };
  }
  const problems: string[] = [];
  const r = reply as Record<string, unknown>;
  const out: Record<string, string> = {};
  for (const key of ["strength", "growth", "ask"]) {
    const raw = r[key];
    if (typeof raw !== "string" || !raw.trim()) {
      problems.push(`${key}: missing`);
      continue;
    }
    const text = raw.trim();
    if (text.length > MAX_LEN) problems.push(`${key}: too long`);
    for (const pid of text.match(PR_ID) ?? []) {
      if (!f.mine.has(pid)) problems.push(`${key}: ${pid} is not this engineer's PR`);
      else if (!f.pr_ids.has(pid)) problems.push(`${key}: ${pid} is not evidence the measurement used`);
    }
    for (const num of text.replace(PR_ID, "").match(NUMBER) ?? []) {
      if (!f.numbers.has(num)) problems.push(`${key}: number ${num} was not computed`);
    }
    if ((verdict === "NO_CHANGE" || verdict === "TOO_LITTLE") && CLAIM_WORDS.test(text)) {
      problems.push(`${key}: claims a time saving the measurement does not show`);
    }
    out[key] = text;
  }
  if (problems.length) return { out: null, problems };
  const cites = [...new Set(Object.values(out).flatMap((t) => t.match(PR_ID) ?? []))].sort();
  return { out: { strength: out.strength, growth: out.growth, ask: out.ask, cites }, problems: [] };
}
