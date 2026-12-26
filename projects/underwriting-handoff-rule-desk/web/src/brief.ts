import { tally, upperBound } from "./engine";
import { RENEWALS, TRIAGE } from "./files";
import { money } from "./guidelines";
import { CURRENT_RULE, keeps, per10, readingTest, wavedThrough } from "./rules";
import { ASK, askedText, plural, rate, ruleLines, verdict } from "./words";
import type { Guardrails, Limits, Rule } from "./types";

export interface BriefInput {
  rule: Rule;
  exception: Partial<Rule>;
  limits: Limits;
  guardrails: Guardrails;
}
export interface Section {
  title: string;
  text?: string[];
  bullets?: string[];
  table?: string[][];
}
export interface Brief {
  title: string;
  decision: string;
  ready: boolean;
  sections: Section[];
}

const percent = (p: number) => `${(100 * p).toFixed(1)}%`;

export function exceptionLines(shared: Rule, exception: Partial<Rule>): string[] {
  const own = { ...shared, ...exception };
  return Object.keys(exception).map((k) => {
    const key = k as keyof Rule;
    if (key === "otherDays") return `Accept papers other than loss runs up to ${own.otherDays} days old, instead of ${shared.otherDays}.`;
    if (key === "lossDays") return `Accept loss runs up to ${own.lossDays} days old, instead of ${shared.lossDays}.`;
    if (key === "threshold") return `Call a reading unsure below ${own.threshold}%, instead of ${shared.threshold}%.`;
    if (key === "ask") return `Ask: ${ASK[own.ask].toLowerCase()}.`;
    const name = { lowConfidence: "an unsure reading", disagree: "sources that disagree", stale: "old papers", brokerOnly: "the broker's word alone", confirmDeclines: "a decline nobody was asked about" }[key];
    return own[key] ? `Also watch for ${name}.` : `Do not watch for ${name}.`;
  });
}

export function makeBrief({ rule, exception, limits, guardrails }: BriefInput): Brief {
  const n = TRIAGE.length;
  const now = tally(TRIAGE, CURRENT_RULE, limits);
  const next = tally(TRIAGE, rule, limits);
  const own = { ...rule, ...exception };
  const renew = tally(RENEWALS, own, limits);
  const shared = tally(RENEWALS, rule, limits);
  const v = verdict(next, n, guardrails);
  const read = readingTest(TRIAGE, rule, limits);
  const renewOk = keeps(renew, RENEWALS.length, guardrails);
  const hasException = Object.keys(exception).length > 0;
  const waved = wavedThrough(TRIAGE, now).map((s) => `${s.insured}, confirmed in ${s.waved!.seconds} seconds`);

  const test: string[] = [
    `This replay takes it that an underwriter who is asked reads the question and answers right. That is not proven.`,
  ];
  if (read.wavedNow) test.push(`Under the rule in use, ${read.wavedNow} of the ${read.savesNow} questions that met a wrong first decision was waved through (${waved.join("; ")}).`);
  if (read.saves && read.mustRead !== null) {
    test.push(
      `Under the new rule, ${plural(read.saves, "question")} put a wrong first decision right. Underwriters must catch at least ${read.mustRead} of the ${read.saves} for the new rule to beat today's ${read.wrongNow} wrong decisions, and all ${read.saves} to match this replay.`,
      `If they wave through the same share as today, expect about ${read.expectedWrong} wrong in ${n} files. So test this first: give underwriters these ${read.saves} files among ordinary ones and count what they catch.`,
    );
  } else test.push("No share of careful reading would make this rule better than the one in use.");

  return {
    title: "Handoff rule for the submission agent",
    ready: v.ok,
    decision: v.ok
      ? "Build it for a test with underwriters. Do not release it to every desk yet."
      : `Do not build this rule yet. ${v.why.join(" ")}`,
    sections: [
      {
        title: "Why",
        text: [
          `The rule in use asks when the agent is unsure. In ${n} files it let ${plural(now.wrong, "wrong decision")} through, and ${now.idle} of its ${now.questions} questions could not have changed the decision.${read.wavedNow ? ` ${read.wavedNow} more wrong decision was asked about and waved through, so ${read.wrongNow} went wrong.` : ""}`,
          "An underwriter's attention should go where the answer matters.",
        ],
      },
      { title: "The rule", bullets: ruleLines(rule) },
      {
        title: "What the replay shows",
        table: [
          [`${n} audited files`, "Rule in use", "New rule", "Limit"],
          ["Wrong decisions let through, if every question is read", String(now.wrong), String(next.wrong), String(guardrails.maxWrong)],
          ["Questions per 10 files", rate(per10(now.questions, n)), rate(per10(next.questions, n)), rate(guardrails.maxPer10)],
          ["Questions that could not change the decision", String(now.idle), String(next.idle), "none set"],
          ["Files nobody had to touch", String(now.untouched), String(next.untouched), "none set"],
        ],
        text: [
          `${next.wrong} of ${n} is a small sample. The true share of wrong decisions could still be as high as ${percent(upperBound(next.wrong, n))} (95% bound). To show it is under 5%, 59 audited files in a row must come out right.`,
          "The rule was also chosen on these same files. Audit a fresh week before trusting it.",
        ],
      },
      { title: "Test this with underwriters before release", text: test },
      {
        title: "Renewals",
        text: [
          `The same rule on ${RENEWALS.length} renewals: ${shared.wrong} wrong, ${rate(per10(shared.questions, RENEWALS.length))} questions per 10 files.${keeps(shared, RENEWALS.length, guardrails) ? " It holds without an exception." : ""}`,
          ...(hasException ? [`With the exception below: ${renew.wrong} wrong, ${rate(per10(renew.questions, RENEWALS.length))} questions per 10 files.${renewOk ? "" : " That still breaks a limit."}`] : renewOk ? [] : ["That breaks a limit. Renewals need an exception before they use it."]),
        ],
        bullets: exceptionLines(rule, exception),
      },
      {
        title: "Guidelines used",
        bullets: [
          `Decline: a class outside appetite, a roof over ${limits.roofYears} years within ${limits.coastMiles} miles of the coast, or losses over ${money(limits.lossesDecline)}.`,
          `Refer: a referral class, value over ${money(limits.authorityTiv)}, value over ${money(limits.coastTiv)} within ${limits.coastMiles} miles of the coast, a fire load without sprinklers over ${money(limits.fireLoadTiv)}, or losses over ${money(limits.lossesRefer)}.`,
        ],
      },
      {
        title: "Acceptance cases",
        text: ["The build is right when the agent does this on each file."],
        table: [
          ["File", "The agent must", "Right decision"],
          ...next.files.map((f, i) => [TRIAGE[i].insured, f.questions.length ? askedText(f.questions).replace(/^Asks/, "Ask") : "Ask nothing", f.right]),
        ],
      },
    ],
  };
}

export function toMarkdown(b: Brief): string {
  const row = (cells: string[]) => `| ${cells.join(" | ")} |`;
  const parts = [`# ${b.title}`, `**${b.decision}**`];
  for (const s of b.sections) {
    parts.push(`## ${s.title}`);
    if (s.table) parts.push([row(s.table[0]), row(s.table[0].map(() => "---")), ...s.table.slice(1).map(row)].join("\n"));
    for (const t of s.text ?? []) parts.push(t);
    if (s.bullets?.length) parts.push(s.bullets.map((x) => `- ${x}`).join("\n"));
  }
  return parts.join("\n\n") + "\n";
}

