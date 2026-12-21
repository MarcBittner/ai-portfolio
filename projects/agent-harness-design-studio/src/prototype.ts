import { COMPONENTS, PATTERNS } from "./library.ts";
import type { CopyAssist, PrototypeSpec } from "./types.ts";
import type { Reply } from "./llm.ts";

export type Chat = (system: string, prompt: string, visitor: string, maxTokens: number) => Promise<Reply | null>;

interface Intent {
  id: string;
  match: RegExp;
  layout: PrototypeSpec["layout"];
  title: string;
  summary: string;
  components: string[];
  patterns: string[];
  notes: string[];
}

const INTENTS: Intent[] = [
  {
    id: "escalation",
    match: /escalat|handoff|hand off|human review|queue|override|approval|approve/i,
    layout: "queue",
    title: "Escalation review queue",
    summary: "A reviewer works through conversations the steering gate held back, in confidence order, with the reason and a one-click approve or override.",
    components: ["status-pill", "conversation-bubble", "trace-step", "button", "callout", "empty-state"],
    patterns: ["confidence-by-actions", "status-not-color-only", "states-by-default"],
    notes: [
      "Rows sort by lowest confidence first so the riskiest handoffs are seen while they are fresh.",
      "Each row states the confidence number and the line it crossed, not only that it escalated.",
      "The empty state tells the reviewer what to do when no conversation is waiting.",
    ],
  },
  {
    id: "eval",
    match: /eval|rubric|score|quality|regression|pass rate|test run/i,
    layout: "scorecard",
    title: "Eval review scorecard",
    summary: "A per-rubric scorecard over synthetic traces: overall pass rate, each rubric's rate, and the failing checks with a plain reason.",
    components: ["score-meter", "eval-score-card", "status-pill", "rule-card", "diff-list"],
    patterns: ["status-not-color-only", "diff-before-save", "review-against-library"],
    notes: [
      "Rubrics are shown separately so a strong average cannot hide a policy failure.",
      "Every failing check names the steering value that caused it.",
      "Changes to the steering version show as a diff next to the score.",
    ],
  },
  {
    id: "steer",
    match: /steer|configure|config|threshold|autonomy|slider|control|setting|tone/i,
    layout: "workbench",
    title: "Steering control panel",
    summary: "The controls a team uses to shape an agent: autonomy, escalation confidence line, tone, tools and guardrails, each change previewed as a diff.",
    components: ["steering-control", "status-pill", "callout", "diff-list", "button"],
    patterns: ["diff-before-save", "confidence-by-actions", "one-source-of-truth"],
    notes: [
      "Every control shows its current value and its effect on the flow before saving.",
      "Conflicting combinations surface as a warning callout, not a silent save.",
      "Saved versions keep the diff so a brand can explain a change to its own team.",
    ],
  },
  {
    id: "library",
    match: /library|design system|component|token|guideline|pattern/i,
    layout: "gallery",
    title: "Shared design library page",
    summary: "Tokens, live components and patterns on one page, rendered from the same definitions the product and prototypes import.",
    components: COMPONENTS.map((c) => c.id),
    patterns: PATTERNS.map(p => p.id),
    notes: [
      "Component previews are the real components, not screenshots.",
      "Each component lists when to use it, what to avoid and its accessibility note.",
      "Patterns encode review norms the team can apply to AI-built screens.",
    ],
  },
  {
    id: "setup",
    match: /empty|onboarding|first-run|set up|setup|start here/i,
    layout: "workbench",
    title: "First-run setup screen",
    summary: "The empty state a new team sees before their first agent exists, with one clear next action and the three screen states designed.",
    components: ["empty-state", "callout", "button", "steering-control"],
    patterns: ["states-by-default", "one-source-of-truth"],
    notes: [
      "The empty state carries the next action instead of a blank panel.",
      "Loading, empty and error states are specified before hand-off.",
    ],
  },
];

const FALLBACK = {
  layout: "workbench" as const,
  title: "Agent Harness prototype",
  summary: "A working prototype composed from the shared design library, with the components and patterns it uses listed beside the preview.",
  components: ["conversation-bubble", "steering-control", "eval-score-card", "callout", "empty-state"],
  patterns: ["one-source-of-truth", "states-by-default"],
  notes: [
    "No specific Harness pattern was recognised, so the prototype starts from the core review workbench.",
    "Try a brief that mentions escalation, eval, steering, the design library or an empty state.",
  ],
};

const COMPONENT_IDS = new Set(COMPONENTS.map((c) => c.id));
const PATTERN_IDS = new Set(PATTERNS.map((p) => p.id));

export function composePrototype(briefRaw: string): PrototypeSpec {
  const brief = String(briefRaw ?? "").trim().slice(0, 500);
  const matched = INTENTS.map((intent, order) => {
    const m = intent.match.exec(brief);
    return m ? { intent, index: m.index, order } : null;
  })
    .filter((x): x is { intent: Intent; index: number; order: number } => x !== null)
    .sort((a, b) => a.index - b.index || a.order - b.order)
    .map((x) => x.intent);
  if (!matched.length) {
    return { ...FALLBACK, brief, components: [...FALLBACK.components], patterns: [...FALLBACK.patterns], notes: [...FALLBACK.notes] };
  }
  const primary = matched[0];
  const components: string[] = [];
  const patterns: string[] = [];
  const notes: string[] = [];
  for (const m of matched) {
    for (const c of m.components) if (!components.includes(c)) components.push(c);
    for (const p of m.patterns) if (!patterns.includes(p)) patterns.push(p);
    for (const n of m.notes) if (!notes.includes(n)) notes.push(n);
  }
  const title = matched.length === 1 ? primary.title : `${primary.title} + ${matched[1].title}`;
  const summary = matched.length === 1 ? primary.summary : `${primary.summary} Also covers: ${matched[1].summary}`;
  return {
    title: title.slice(0, 90),
    summary: summary.slice(0, 260),
    layout: primary.layout,
    components: components.filter((c) => COMPONENT_IDS.has(c)),
    patterns: patterns.filter((p) => PATTERN_IDS.has(p)),
    notes,
    brief,
  };
}

export const SAMPLE_BRIEFS: { label: string; brief: string }[] = [
  {
    label: "Escalation review queue",
    brief: "Add an escalation review queue where a reviewer sees low-confidence conversations with a one-click override.",
  },
  {
    label: "Eval review scorecard",
    brief: "Design an eval review scorecard that shows each rubric pass rate and the failing checks.",
  },
  {
    label: "Steering control panel",
    brief: "Prototype a steering control panel for autonomy, escalation threshold and tone.",
  },
  {
    label: "Empty state for a new team",
    brief: "Show an empty state for a first-run setup screen before any agent exists.",
  },
];

function clean(s: string): string {
  return s.replace(/\s+/g, " ").trim().replace(/!+/g, ".");
}

export async function assistCopy(briefRaw: string, chat?: Chat, visitor = ""): Promise<CopyAssist> {
  const spec = composePrototype(briefRaw);
  const brief = String(briefRaw ?? "").trim().slice(0, 500);
  if (chat && brief) {
    const system =
      "You are a product design assistant for an Agent Harness. Reply with exactly two lines: 'TITLE: <max 8 words>' and 'HELPER: <one sentence, max 22 words>'. Do not invent numbers, metrics or customer names.";
    const prompt = `Prototype brief: ${brief}`;
    const reply = await chat(system, prompt, visitor, 120);
    if (reply) {
      const text = reply.text;
      const titleMatch = /TITLE:\s*(.+)/i.exec(text);
      const helperMatch = /HELPER:\s*(.+)/i.exec(text);
      const title = clean(titleMatch?.[1] ?? "");
      const helper = clean(helperMatch?.[1] ?? "");
      const digitsInBrief = new Set(brief.match(/\d+/g) ?? []);
      const invented = (helper.match(/\d+/g) ?? []).some((d) => !digitsInBrief.has(d));
      if (title.length >= 2 && title.length <= 64 && helper.length >= 8 && helper.length <= 160 && !invented) {
        return { title, helper, engine: "model", tier: reply.tier || "model", label: reply.label || "model" };
      }
    }
  }
  return { title: spec.title, helper: spec.summary, engine: "rules", tier: "offline", label: "rules (no model call)" };
}
