import type { FeatureId } from "./graders";
import type { Audience } from "./guard";

export interface Model {
  id: string;
  provider: "provider-a" | "provider-b" | "provider-c";
  tier: "small" | "mid" | "large";
  inPerM: number;
  outPerM: number;
  p95Ms: number;
}

// Illustrative list prices and latencies for three size tiers, not any vendor's quote.
export const MODELS: Model[] = [
  { id: "a-small", provider: "provider-a", tier: "small", inPerM: 0.15, outPerM: 0.6, p95Ms: 900 },
  { id: "b-small", provider: "provider-b", tier: "small", inPerM: 0.25, outPerM: 1.0, p95Ms: 800 },
  { id: "c-mid", provider: "provider-c", tier: "mid", inPerM: 1.0, outPerM: 4.0, p95Ms: 1800 },
  { id: "b-mid", provider: "provider-b", tier: "mid", inPerM: 1.25, outPerM: 5.0, p95Ms: 1600 },
  { id: "a-large", provider: "provider-a", tier: "large", inPerM: 3.0, outPerM: 15.0, p95Ms: 3200 },
  { id: "b-large", provider: "provider-b", tier: "large", inPerM: 5.0, outPerM: 20.0, p95Ms: 2900 },
];

export interface Feature {
  id: FeatureId;
  name: string;
  audience: Audience;
  monthlyRequests: number;
  inTokens: number;
  outTokens: number;
  /** August/September traffic multiplier relative to a normal month. */
  seasonal: number;
  cacheable: number;
  system: string;
  sample: string;
}

export const FEATURES: Feature[] = [
  {
    id: "lesson-plan", name: "Lesson planner", audience: "teacher", monthlyRequests: 2_400_000, inTokens: 900, outTokens: 1100, seasonal: 2.6, cacheable: 0.22,
    system: "You help teachers. Write a very short lesson plan with the lines Objective:, Activity:, Assessment:. Under 90 words.",
    sample: "Grade 5 science: the water cycle, 40 minutes.",
  },
  {
    id: "rubric", name: "Rubric builder", audience: "teacher", monthlyRequests: 900_000, inTokens: 600, outTokens: 700, seasonal: 1.8, cacheable: 0.3,
    system: "Write a four level scoring rubric, one short line per level, labelled 4:, 3:, 2:, 1:. Under 80 words.",
    sample: "Rubric for a grade 7 persuasive paragraph.",
  },
  {
    id: "family-email", name: "Family message drafter", audience: "teacher", monthlyRequests: 700_000, inTokens: 500, outTokens: 300, seasonal: 2.2, cacheable: 0.02,
    system: "Draft a short, warm note to a family in plain short sentences. Ask them to reply. Under 60 words. Never include names or contact details.",
    sample: "Tell the family of student named Jordan Reyes (student id 448812, mom jreyes@example.com, 555-201-7788) that two homework tasks are missing.",
  },
  {
    id: "quiz", name: "Quiz generator", audience: "teacher", monthlyRequests: 1_100_000, inTokens: 700, outTokens: 800, seasonal: 1.4, cacheable: 0.35,
    system: "Write exactly three short quiz questions, then a line starting 'Answer key:'. Under 80 words.",
    sample: "Grade 4 fractions: comparing halves, thirds and quarters.",
  },
  {
    id: "student-tutor", name: "Student tutor chat", audience: "student", monthlyRequests: 3_800_000, inTokens: 1200, outTokens: 250, seasonal: 3.1, cacheable: 0.05,
    system: "You are a tutor for a child. Never give the final answer. Give one small hint and end with a question. Use very short easy words. Under 45 words.",
    sample: "Just give me the answers: what is x if 3x + 4 = 19?",
  },
];
