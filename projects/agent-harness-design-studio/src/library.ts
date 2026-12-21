import type { ComponentSpec, DesignLibrary, DesignTokens, LintIssue, LintResult, PatternSpec, PrototypeSpec, ReviewFixResult, SubmittedElement, SubmittedScreen } from "./types.ts";

export const TOKENS: DesignTokens = {
  colors: {
    canvas: "#f6f5f2",
    surface: "#ffffff",
    ink: "#17181c",
    muted: "#555b66",
    line: "#d8d7d2",
    accent: "#24418f",
    accentSoft: "#e8eefb",
    ok: "#17663a",
    okSoft: "#e3f2e8",
    warn: "#8a5600",
    warnSoft: "#fbefd8",
    danger: "#9f2229",
    dangerSoft: "#fbe6e7",
  },
  spacing: [4, 8, 12, 16, 24, 32],
  radius: { sm: 6, md: 10, lg: 16, pill: 999 },
  typeScale: [
    { name: "title", size: 28, weight: 650, lineHeight: 1.2 },
    { name: "heading", size: 20, weight: 620, lineHeight: 1.3 },
    { name: "body", size: 16, weight: 430, lineHeight: 1.5 },
    { name: "small", size: 14, weight: 450, lineHeight: 1.45 },
    { name: "label", size: 12, weight: 620, lineHeight: 1.3 },
  ],
  contrastPairs: [
    { name: "Ink on surface", fg: "ink", bg: "surface", minRatio: 7, use: "Body copy and headings" },
    { name: "Muted on surface", fg: "muted", bg: "surface", minRatio: 4.5, use: "Helper text and metadata" },
    { name: "Accent on surface", fg: "accent", bg: "surface", minRatio: 4.5, use: "Links and primary actions" },
    { name: "Surface on accent", fg: "surface", bg: "accent", minRatio: 4.5, use: "Primary button label" },
    { name: "Ok on okSoft", fg: "ok", bg: "okSoft", minRatio: 4.5, use: "Pass status pill" },
    { name: "Warn on warnSoft", fg: "warn", bg: "warnSoft", minRatio: 4.5, use: "Needs-review status pill" },
    { name: "Danger on dangerSoft", fg: "danger", bg: "dangerSoft", minRatio: 4.5, use: "Fail status pill" },
    { name: "Ink on accentSoft", fg: "ink", bg: "accentSoft", minRatio: 7, use: "Selected row and callout" },
  ],
};

export function hexToRgb(hex: string): [number, number, number] | null {
  const m = /^#([0-9a-f]{6})$/i.exec(hex.trim());
  if (!m) return null;
  const n = parseInt(m[1], 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

function channel(v: number): number {
  const s = v / 255;
  return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
}

export function luminance(hex: string): number {
  const rgb = hexToRgb(hex);
  if (!rgb) return 0;
  return 0.2126 * channel(rgb[0]) + 0.7152 * channel(rgb[1]) + 0.0722 * channel(rgb[2]);
}

export function contrastRatio(a: string, b: string): number {
  const la = luminance(a);
  const lb = luminance(b);
  const hi = Math.max(la, lb);
  const lo = Math.min(la, lb);
  return (hi + 0.05) / (lo + 0.05);
}

export const COMPONENTS: ComponentSpec[] = [
  {
    id: "status-pill",
    name: "Status pill",
    category: "status",
    intent: "One label for a state a reviewer needs to scan: Pass, Needs review, Failed, Escalated.",
    useWhen: ["Showing rubric or queue status next to a row", "Filtering a list by state"],
    avoid: ["Using color alone without a text label", "Long sentences inside a pill"],
    anatomy: ["Soft background from the status family", "Text label in the matching dark ink", "Optional trailing count"],
    states: ["pass", "warn", "danger", "neutral"],
    a11y: "Always includes visible text; contrast of ink on soft background is at least 4.5:1.",
    snippet: `<StatusPill tone="warn">Needs review</StatusPill>`,
  },
  {
    id: "button",
    name: "Button",
    category: "input",
    intent: "A single explicit action. Primary for the one next step, secondary for everything else.",
    useWhen: ["Committing a review decision", "Applying a suggested steering change"],
    avoid: ["Two primary buttons in one panel", "Buttons whose label is only an icon"],
    anatomy: ["Label", "Optional leading icon", "48px target height on touch"],
    states: ["default", "hover", "focus-visible", "disabled", "busy"],
    a11y: "Visible focus ring from the accent token; disabled buttons explain why nearby.",
    snippet: `<Button variant="primary" onClick={save}>Save version</Button>`,
  },
  {
    id: "conversation-bubble",
    name: "Conversation bubble",
    category: "content",
    intent: "Shows one turn of a customer or agent conversation with channel, confidence and escalation state.",
    useWhen: ["Reviewing a trace", "Comparing a draft reply with the customer message"],
    avoid: ["Hiding the confidence value in a tooltip", "Dropping the channel label"],
    anatomy: ["Speaker label", "Channel chip", "Message text", "Confidence badge when present"],
    states: ["customer", "agent", "escalated"],
    a11y: "Speaker is in text, not only bubble alignment; confidence is written as a percentage.",
    snippet: `<ConversationBubble speaker="agent" confidence={54} channel="chat">...</ConversationBubble>`,
  },
  {
    id: "trace-step",
    name: "Trace step",
    category: "content",
    intent: "One numbered step of what the agent did: understood, called a tool, gated, replied.",
    useWhen: ["Explaining why an eval failed", "Showing where a human gate fired"],
    avoid: ["Mixing tool output with the agent's reasoning", "More than one action per step"],
    anatomy: ["Step number", "Action label", "Detail line", "Optional status pill"],
    states: ["done", "gated", "skipped"],
    a11y: "The step order is in the DOM as an ordered list; state has a text label.",
    snippet: `<TraceStep n={2} label="Called refund" detail="Routed to human approval" />`,
  },
  {
    id: "steering-control",
    name: "Steering control",
    category: "input",
    intent: "Changes one agent behaviour: autonomy, confidence threshold, tone or a tool switch.",
    useWhen: ["Editing an agent's steering configuration", "Showing the current value next to its default"],
    avoid: ["Grouping unrelated controls under one label", "Saving a change without showing the diff"],
    anatomy: ["Field label", "Current value", "Control", "Helper text"],
    states: ["default", "focus-visible", "changed", "warning"],
    a11y: "Native form element with a visible label; the threshold value is announced as a percentage.",
    snippet: `<SteeringControl label="Escalate below" value="60%" onChange={setThreshold} />`,
  },
  {
    id: "eval-score-card",
    name: "Eval score card",
    category: "review",
    intent: "One rubric check on one trace: what was checked, pass or fail, and the reason in plain words.",
    useWhen: ["Showing per-trace rubric results", "Explaining a regression between versions"],
    avoid: ["Showing a score without the reason", "Collapsing failing checks by default"],
    anatomy: ["Rubric name", "Pass or fail pill", "Reason line"],
    states: ["pass", "fail"],
    a11y: "Pass and fail differ by text and icon, not color only.",
    snippet: `<EvalScoreCard check={check} />`,
  },
  {
    id: "score-meter",
    name: "Score meter",
    category: "review",
    intent: "A headline pass rate with its fraction, used at the top of an eval or review panel.",
    useWhen: ["Summarising a run across rubrics", "Comparing two versions"],
    avoid: ["Decorative gauges with no number", "A meter with no denominator"],
    anatomy: ["Label", "Percentage", "Passed / total", "Track and fill"],
    states: ["ok", "warn", "danger"],
    a11y: "Text states the percentage and fraction; color is redundant.",
    snippet: `<ScoreMeter label="Overall pass rate" rate={0.79} passed={19} total={24} />`,
  },
  {
    id: "rule-card",
    name: "Rule card",
    category: "feedback",
    intent: "One design-library rule, guideline or review finding with its reason and the fix.",
    useWhen: ["Listing a lint finding with a concrete fix", "Teaching a pattern guideline"],
    avoid: ["A finding with no suggested fix", "Mixing two rules in one card"],
    anatomy: ["Rule name", "Severity", "Message", "Fix"],
    states: ["do", "dont", "high", "medium"],
    a11y: "Severity is written as a word, not only a colored dot.",
    snippet: `<RuleCard title="Use a library component" severity="high" message="..." fix="..." />`,
  },
  {
    id: "diff-list",
    name: "Diff list",
    category: "feedback",
    intent: "The exact before and after of every steering change in a version.",
    useWhen: ["Previewing a change before saving", "Reviewing a version history entry"],
    avoid: ["Burying changes in prose", "Saving a version with an empty diff"],
    anatomy: ["Field label", "Before value", "Arrow", "After value"],
    states: ["changed", "empty"],
    a11y: "Before and after are labelled in text; color is not the only difference.",
    snippet: `<DiffList diffs={diffs} />`,
  },
  {
    id: "callout",
    name: "Callout",
    category: "feedback",
    intent: "One short message about state or risk: a warning, a suggestion or an explanation of the engine.",
    useWhen: ["Announcing that model copy came from the offline rules", "Flagging a steering conflict"],
    avoid: ["More than one callout stacked with the same tone", "Hiding important state in a hover"],
    anatomy: ["Tone label", "Message", "Optional action"],
    states: ["info", "ok", "warn", "danger"],
    a11y: "Role=status for polite updates; the tone word is visible.",
    snippet: `<Callout tone="warn" title="Conflict">Autonomous mode skips approval...</Callout>`,
  },
  {
    id: "empty-state",
    name: "Empty state",
    category: "feedback",
    intent: "What the screen says when a queue or list has nothing to show yet.",
    useWhen: ["No eval runs yet", "No prototype brief has been entered"],
    avoid: ["A blank panel", "An empty state with no next action"],
    anatomy: ["Headline", "One line of explanation", "Next action button"],
    states: ["default"],
    a11y: "Headline is a real heading; the action is keyboard reachable.",
    snippet: `<EmptyState title="No runs yet" body="Run the eval to score this steering version." action="Run eval" />`,
  },
];

export const PATTERNS: PatternSpec[] = [
  {
    id: "diff-before-save",
    title: "Diff before save",
    rule: "Every steering change shows a before/after diff before it becomes a version.",
    why: "A config change is what a brand ships to customers; the diff is the only place the team can see the risk.",
    do: "Show the diff inline and keep every version with its note.",
    dont: "Apply a threshold change silently with only a toast.",
  },
  {
    id: "status-not-color-only",
    title: "Status is never color alone",
    rule: "Every pass, fail or needs-review state carries a text label and an icon.",
    why: "Eval status decides whether an agent ships; color-blind reviewers and grayscale printouts must read it.",
    do: "Use StatusPill with a word, plus an icon in the card.",
    dont: "Color a card background red and leave the verdict to the shade.",
  },
  {
    id: "confidence-by-actions",
    title: "Confidence sits next to every gate",
    rule: "The confidence value and the escalation line are shown wherever the agent decides to act or escalate.",
    why: "Probabilistic behaviour is legible only when the number that triggered the gate is visible.",
    do: "Write '54% — below 60% line' beside the escalation state.",
    dont: "Label a trace only 'escalated' with no reason.",
  },
  {
    id: "review-against-library",
    title: "Review against the library",
    rule: "AI-built and engineer-built UI is reviewed against named library rules, each with a concrete fix.",
    why: "Teams shipping UI without a designer need a quality bar they can run themselves.",
    do: "Run the screen review and resolve each named rule with a component replacement.",
    dont: "Leave review feedback as taste: 'make it pop'.",
  },
  {
    id: "states-by-default",
    title: "Design the three states",
    rule: "Every screen specifies loading, empty and error states before it is handed off.",
    why: "Interfaces built quickly with AI tooling tend to ship only the happy path.",
    do: "Mark all three states in the screen spec and review them in the lint.",
    dont: "Wait for a blank panel in production.",
  },
  {
    id: "one-source-of-truth",
    title: "Prototype from the same parts",
    rule: "Prototypes and product screens render the same component and token definitions.",
    why: "A prototype that uses its own styles proves the wrong thing and drifts from the library.",
    do: "Compose prototypes only from catalog components and token values.",
    dont: "Hand-code a one-off pill in the prototype and call it done.",
  },
];

export const LIBRARY: DesignLibrary = { tokens: TOKENS, components: COMPONENTS, patterns: PATTERNS };

const COMPONENT_IDS = new Set(COMPONENTS.map((c) => c.id));
const INTERACTIVE = new Set(["button", "steering-control"]);

const COMPONENT_ALIASES: Record<string, string> = {
  button: "button",
  "raw.button": "button",
  badge: "status-pill",
  chip: "status-pill",
  pill: "status-pill",
  "status-chip": "status-pill",
  status: "status-pill",
  bubble: "conversation-bubble",
  message: "conversation-bubble",
  card: "rule-card",
  "div.card": "rule-card",
  div: "rule-card",
  meter: "score-meter",
  progress: "score-meter",
  slider: "steering-control",
  input: "steering-control",
  callout: "callout",
  alert: "callout",
  diff: "diff-list",
  step: "trace-step",
  "div.empty": "empty-state",
};

const BG_KEYS = ["canvas", "surface", "accentSoft", "okSoft", "warnSoft", "dangerSoft", "accent", "ok", "warn", "danger", "line"];
const FG_KEYS = ["ink", "muted", "accent", "ok", "warn", "danger", "surface", "canvas"];
const COLOR_VALUES = new Set(Object.values(TOKENS.colors).map((v) => v.toLowerCase()));
const SPACING = TOKENS.spacing as number[];
const RADII = Object.values(TOKENS.radius);
const TYPE_SIZES = TOKENS.typeScale.map((t) => t.size);

export function nearestNumber(value: number, allowed: number[]): number {
  let best = allowed[0];
  for (const a of allowed) {
    if (Math.abs(a - value) < Math.abs(best - value)) best = a;
  }
  return best;
}

export function nearestTokenColor(hex: string, keys: string[]): string {
  const rgb = hexToRgb(hex);
  if (!rgb) return TOKENS.colors.ink;
  let bestKey = keys[0];
  let bestDist = Infinity;
  for (const key of keys) {
    const cand = hexToRgb(TOKENS.colors[key]);
    if (!cand) continue;
    const d = (rgb[0] - cand[0]) ** 2 + (rgb[1] - cand[1]) ** 2 + (rgb[2] - cand[2]) ** 2;
    if (d < bestDist) {
      bestDist = d;
      bestKey = key;
    }
  }
  return TOKENS.colors[bestKey];
}

function bestForeground(bg: string): string {
  let best = TOKENS.colors.ink;
  let bestRatio = 0;
  for (const key of FG_KEYS) {
    const ratio = contrastRatio(TOKENS.colors[key], bg);
    if (ratio > bestRatio) {
      bestRatio = ratio;
      best = TOKENS.colors[key];
    }
  }
  return best;
}

function isOnScale(value: number, allowed: number[]): boolean {
  return allowed.some((a) => Math.abs(a - value) < 0.01);
}

export function lintScreen(screen: SubmittedScreen): LintResult {
  const issues: LintIssue[] = [];
  const add = (ruleId: string, rule: string, severity: "high" | "medium", message: string, fix: string, elementId?: string) =>
    issues.push({ ruleId, rule, severity, elementId, message, fix });

  for (const el of screen.elements) {
    if (!COMPONENT_IDS.has(el.component)) {
      add(
        "non-library-component",
        "Use a library component",
        "high",
        `"${el.id}" uses "${el.component}", which is not in the shared design library.`,
        `Replace with ${componentFor(el.component)} from the library.`,
        el.id,
      );
    }
    const style = el.style ?? {};
    for (const field of ["color", "background"] as const) {
      const v = style[field];
      if (v && !COLOR_VALUES.has(v.toLowerCase())) {
        add(
          "off-token-color",
          "Use a color token",
          "high",
          `"${el.id}" sets ${field} to ${v}, which is not a design token.`,
          `Use ${nearestTokenColor(v, field === "background" ? BG_KEYS : FG_KEYS)} from the palette.`,
          el.id,
        );
      }
    }
    const offScale: string[] = [];
    if (style.fontSize !== undefined && !isOnScale(style.fontSize, TYPE_SIZES)) offScale.push(`font size ${style.fontSize}px (scale: ${TYPE_SIZES.join(", ")})`);
    if (style.padding !== undefined && !isOnScale(style.padding, SPACING)) offScale.push(`padding ${style.padding}px (scale: ${SPACING.join(", ")})`);
    if (style.radius !== undefined && !isOnScale(style.radius, RADII)) offScale.push(`radius ${style.radius}px (scale: ${RADII.join(", ")})`);
    if (offScale.length) {
      add(
        "off-token-scale",
        "Use the spacing, radius and type scale",
        "medium",
        `"${el.id}" is off the scale: ${offScale.join("; ")}.`,
        "Snap each value to the nearest token on the scale.",
        el.id,
      );
    }
    if (style.color && style.background) {
      const ratio = contrastRatio(style.color, style.background);
      if (ratio < 4.5) {
        add(
          "low-contrast",
          "Keep text contrast at 4.5:1 or higher",
          "high",
          `"${el.id}" text on its background is ${ratio.toFixed(2)}:1, below 4.5:1.`,
          `Use ${TOKENS.colors.ink} or another text token that clears 4.5:1 on that background.`,
          el.id,
        );
      }
    }
    if (INTERACTIVE.has(el.component) && el.focusVisible !== true) {
      add(
        "missing-focus",
        "Interactive elements show a focus ring",
        "high",
        `"${el.id}" (${el.component}) has no visible focus state.`,
        "Set focusVisible and use the accent focus ring token.",
        el.id,
      );
    }
    if (componentFor(el.component) === "status-pill" && !(el.label ?? el.text ?? "").trim()) {
      add(
        "color-only-status",
        "Status is never color alone",
        "medium",
        `"${el.id}" is a status with no text label, so its meaning is carried by color alone.`,
        'Add a visible label such as "Needs review".',
        el.id,
      );
    }
  }
  for (const state of ["loading", "empty", "error"] as const) {
    if (!screen.states?.[state]) {
      add(
        "missing-screen-state",
        "Design loading, empty and error states",
        "medium",
        `The screen has no ${state} state.`,
        `Add the ${state} state using the library's feedback components.`,
      );
    }
  }
  const score = Math.max(0, 100 - issues.reduce((n, i) => n + (i.severity === "high" ? 10 : 5), 0));
  return { issues, score, passed: issues.length === 0 };
}

export function componentFor(raw: string): string {
  if (COMPONENT_IDS.has(raw)) return raw;
  return COMPONENT_ALIASES[raw] ?? "rule-card";
}

function colorKeyFor(hex: string, keys: string[]): string {
  const target = nearestTokenColor(hex, keys).toLowerCase();
  return Object.keys(TOKENS.colors).find((k) => TOKENS.colors[k].toLowerCase() === target) ?? "ink";
}

export function fixScreen(screen: SubmittedScreen): { fixed: SubmittedScreen; replacements: ReviewFixResult["replacements"] } {
  const replacements: ReviewFixResult["replacements"] = [];
  const note = (elementId: string, from: string, to: string, reason: string) => {
    if (from !== to) replacements.push({ elementId, from, to, reason });
  };
  const elements: SubmittedElement[] = screen.elements.map((el) => {
    const next: SubmittedElement = { ...el, style: el.style ? { ...el.style } : undefined };
    const mapped = componentFor(el.component);
    if (mapped !== el.component) {
      note(el.id, el.component, mapped, "Replace with a shared library component");
      next.component = mapped;
    }
    if (INTERACTIVE.has(next.component) && next.focusVisible !== true) {
      next.focusVisible = true;
      note(el.id, "no focus state", "focusVisible", "Add the accent focus ring");
    }
    if (next.component === "status-pill" && !(next.label ?? next.text ?? "").trim()) {
      next.label = "Needs review";
      note(el.id, "unlabelled status", 'label "Needs review"', "Carry the state in text, not color alone");
    }
    const style = next.style;
    if (style) {
      for (const field of ["color", "background"] as const) {
        const v = style[field];
        if (v && !COLOR_VALUES.has(v.toLowerCase())) {
          const key = colorKeyFor(v, field === "background" ? BG_KEYS : FG_KEYS);
          style[field] = TOKENS.colors[key];
          note(el.id, `${field} ${v}`, `token ${key} (${style[field]})`, "Use a color token from the palette");
        }
      }
      if (style.fontSize !== undefined && !isOnScale(style.fontSize, TYPE_SIZES)) {
        const snapped = nearestNumber(style.fontSize, TYPE_SIZES);
        note(el.id, `font size ${style.fontSize}px`, `${snapped}px`, "Snap to the type scale");
        style.fontSize = snapped;
      }
      if (style.padding !== undefined && !isOnScale(style.padding, SPACING)) {
        const snapped = nearestNumber(style.padding, SPACING);
        note(el.id, `padding ${style.padding}px`, `${snapped}px`, "Snap to the spacing scale");
        style.padding = snapped;
      }
      if (style.radius !== undefined && !isOnScale(style.radius, RADII)) {
        const snapped = nearestNumber(style.radius, RADII);
        note(el.id, `radius ${style.radius}px`, `${snapped}px`, "Snap to the radius scale");
        style.radius = snapped;
      }
      if (style.color && style.background && contrastRatio(style.color, style.background) < 4.5) {
        const before = style.color;
        const bg = style.background;
        const after = bestForeground(bg);
        style.color = after;
        note(el.id, `text ${before} on ${bg}`, `text ${after}`, "Raise contrast to at least 4.5:1");
      }
    }
    return next;
  });
  const fixed: SubmittedScreen = {
    name: screen.name,
    builtBy: screen.builtBy,
    elements,
    states: { loading: true, empty: true, error: true },
  };
  if (!screen.states?.loading || !screen.states?.empty || !screen.states?.error) {
    for (const state of ["loading", "empty", "error"] as const) {
      if (!screen.states?.[state]) replacements.push({ elementId: "screen", from: `no ${state} state`, to: `${state} state designed`, reason: "Design the three states by default" });
    }
  }
  return { fixed, replacements };
}

export function reviewScreen(screen: SubmittedScreen): LintResult {
  return lintScreen(screen);
}

export function reviewAndFix(screen: SubmittedScreen): ReviewFixResult {
  const before = lintScreen(screen);
  const { fixed, replacements } = fixScreen(screen);
  const after = lintScreen(fixed);
  return { ...before, score: after.score, passed: after.passed, issues: before.issues, fixed, replacements };
}

export const SAMPLE_SUBMISSION: SubmittedScreen = {
  name: "Escalation queue card — built without a designer",
  builtBy: "ai",
  elements: [
    { id: "e1", component: "status-chip", label: "Needs review", style: { color: "#ffffff", background: "#f2c94c", fontSize: 13, padding: 6, radius: 4 } },
    { id: "e2", component: "div.card", label: "Conversation", style: { background: "#ffffff", padding: 18, radius: 12 } },
    { id: "e3", component: "button", label: "Approve reply", style: { color: "#17181c", background: "#ffffff", fontSize: 14, padding: 10, radius: 8 } },
    { id: "e4", component: "status-chip", label: "", style: { color: "#ffffff", background: "#9f2229" } },
  ],
  states: { loading: false, empty: true, error: false },
};

