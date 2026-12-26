import type { Answer } from "../server/check.js";

/** Wrong answers a model can give for the sample comment. The real check runs on them. */
export const FAULTS: { name: string; said: string; watch: string; make: (a: Answer) => Answer }[] = [
  {
    name: "Pick one Maria",
    said: "The answer is sure that Maria is Maria Santos.",
    watch: "Maria sat",
    make: (a) => a.map((p) => (p.quote.startsWith("Maria ") ? { ...p, caregiverIds: ["maria-s"] } : p)),
  },
  {
    name: "Call the wrong pills thanks",
    said: "The answer turns the whole pill sentence into thanks for Priya.",
    watch: "wrong pills",
    make: (a) => {
      const i = a.findIndex((p) => p.quote.includes("wrong pills"));
      return i < 0 ? a : [...a.slice(0, i), { quote: `${a[i].quote} ${a[i + 1].quote}`, kind: "thanks", caregiverIds: ["priya"] }, ...a.slice(i + 2)];
    },
  },
  {
    name: "Leave out the complaint",
    said: "The answer says nothing about the call bell.",
    watch: "call bell",
    make: (a) => a.filter((p) => !p.quote.includes("call bell")),
  },
  {
    name: "Make up a quote",
    said: 'The answer adds "Danny saved my life", which the patient did not write.',
    watch: "saved my life",
    make: (a) => [...a, { quote: "Danny saved my life.", kind: "thanks", caregiverIds: ["daniel"] }],
  },
];
