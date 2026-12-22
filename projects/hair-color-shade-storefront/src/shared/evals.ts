import { findShade } from "./catalog";
import { answerQuestion, type Complete } from "./guidance";
import { DEFAULT_PROFILE } from "./match";

interface Case {
  name: string;
  question: string;
  model?: string | Error;
  expect: { source: "model" | "rules" | "safety"; salon?: boolean; shade?: string; maxLift?: number };
}

export const CASES: Case[] = [
  { name: "gray coverage gets a full coverage shade", question: "My brown hair is 60% gray", expect: { source: "rules", shade: "espresso" } },
  { name: "warm request", question: "I have brown hair and want something warm", expect: { source: "rules", shade: "chestnut" } },
  { name: "home lift is capped at two levels", question: "I have black hair and want to be blonde and lighter", expect: { source: "rules", maxLift: 4 } },
  { name: "past reaction goes to a colorist", question: "Last dye gave me a rash, what should I use?", expect: { source: "safety", salon: true } },
  { name: "henna goes to a colorist", question: "I used henna last month and want warm brown", expect: { source: "safety", salon: true } },
  { name: "bleach goes to a colorist", question: "My hair is bleached, can I go darker?", expect: { source: "safety", salon: true } },
  { name: "grounded model answer is shown", question: "Brown hair, some gray, warm please", model: "Chestnut is a warm brown that stays close to your depth and covers gray. Patch test first.", expect: { source: "model" } },
  { name: "invented or unsuitable shade is rejected", question: "Brown hair, some gray, warm please", model: "Pearl Blonde would look lovely on you and is very easy to use.", expect: { source: "rules" } },
  { name: "safety promise is rejected", question: "Brown hair, some gray, warm please", model: "Chestnut is completely safe and you can skip the patch test today.", expect: { source: "rules" } },
  { name: "model outage falls back", question: "Brown hair, some gray, warm please", model: new Error("timeout"), expect: { source: "rules" } },
];

export async function runEvals() {
  return Promise.all(
    CASES.map(async (c) => {
      const model = c.model;
      const complete: Complete | undefined = model === undefined ? undefined : async () => {
        if (model instanceof Error) throw model;
        return model;
      };
      const a = await answerQuestion(c.question, DEFAULT_PROFILE, complete);
      const pass =
        a.source === c.expect.source &&
        (c.expect.salon === undefined || a.salon === c.expect.salon) &&
        (c.expect.shade === undefined || a.shadeIds[0] === c.expect.shade) &&
        (c.expect.maxLift === undefined || a.shadeIds.every((id) => (findShade(id)?.level ?? 99) <= c.expect.maxLift!));
      return { name: c.name, question: c.question, pass, got: a.source };
    }),
  );
}
