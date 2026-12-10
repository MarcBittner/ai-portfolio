export const HOOKS = ["problem", "question", "social_proof", "demo", "offer", "founder_story"] as const;
export type Hook = (typeof HOOKS)[number];
export type Tag = Hook | "unclear";

export const HOOK_LABEL: Record<Tag, string> = {
  problem: "Problem first",
  question: "Question",
  social_proof: "Social proof",
  demo: "Show the product",
  offer: "Offer",
  founder_story: "Founder story",
  unclear: "Unclear",
};
