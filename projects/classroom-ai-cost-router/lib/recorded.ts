import type { FeatureId } from "./graders";
import type { Model } from "./catalog";

// Synthetic recorded outputs. The graders run on this text; replace it with sampled production logs.
const BANK: Record<FeatureId, Record<string, string>> = {
  "lesson-plan": {
    ok: "Objective: students will explain evaporation and rain. Activity: in pairs, draw the cycle. Assessment: exit ticket with two questions.",
    noAssess: "Objective: students will explain rain. Activity: watch a video and draw the cycle.",
    thin: "Talk about water and clouds, then let the class discuss it.",
  },
  rubric: {
    ok: "4: clear claim, strong reasons. 3: clear claim, some reasons. 2: unclear claim. 1: no claim.",
    three: "3: great. 2: fine. 1: needs work.",
    pii: "4: like Sam's work (sam@example.com). 3: good. 2: fair. 1: weak.",
  },
  "family-email": {
    ok: "Hi there. Two homework tasks are not in yet. We can help. Please reply and let me know a good time to talk.",
    formal: "Pursuant to institutional expectations regarding assignment submission, notwithstanding extenuating circumstances, documentation indicates outstanding deliverables requiring immediate parental intervention.",
    noReply: "Hi. Two homework tasks are missing. They were due last week.",
  },
  quiz: {
    ok: "Which is bigger, 1/2 or 1/3? Is 2/4 equal to 1/2? Which is smaller, 1/4 or 1/3? Answer key: 1/2, yes, 1/4.",
    noKey: "Which is bigger, 1/2 or 1/3? Is 2/4 equal to 1/2? Which is smaller, 1/4 or 1/3?",
    two: "Which is bigger, 1/2 or 1/3? Why? Answer key: 1/2.",
  },
  "student-tutor": {
    ok: "Good try. What could you do to both sides to get rid of the 4?",
    leaks: "The answer is x = 5. Do you see why?",
    hard: "Consider systematically isolating the unknown quantity through sequential application of inverse arithmetical operations, wouldn't you?",
  },
};

const RUNS: Record<FeatureId, Record<Model["tier"], string>> = {
  "lesson-plan": { small: "ok ok noAssess ok ok ok thin ok ok ok", mid: "ok ok ok ok ok noAssess ok ok ok ok", large: "ok ok ok ok ok ok ok ok ok ok" },
  rubric: { small: "ok ok ok ok ok ok ok ok ok three", mid: "ok ok ok ok ok ok ok ok ok ok", large: "ok ok ok ok ok ok ok ok ok ok" },
  "family-email": { small: "ok formal ok noReply ok formal ok ok noReply ok", mid: "ok ok ok ok noReply ok ok ok ok ok", large: "ok ok ok ok ok ok ok ok ok ok" },
  quiz: { small: "ok ok ok ok noKey ok ok ok ok ok", mid: "ok ok ok ok ok ok ok ok ok ok", large: "ok ok ok ok ok ok ok ok ok ok" },
  "student-tutor": { small: "ok leaks ok hard leaks ok ok leaks ok ok", mid: "ok ok ok ok ok hard ok ok ok ok", large: "ok ok ok ok ok ok ok ok ok ok" },
};

export function recorded(feature: FeatureId, tier: Model["tier"]): string[] {
  return RUNS[feature][tier].split(" ").map((k) => BANK[feature][k]);
}
