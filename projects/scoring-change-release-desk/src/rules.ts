export type Item =
  | { id: string; kind: "multi"; prompt: string; choices: string[]; key: number[]; points: number }
  | { id: string; kind: "numeric"; prompt: string; key: number; points: number }
  | { id: string; kind: "single"; prompt: string; choices: string[]; key: number; points: number };

export type Answer = number[] | string | number;

export type Rule = (item: Item, answer: Answer) => number;

// Each rule is self-contained: the screen shows rule.toString(), so what is read is what runs.
export const currentRule: Rule = (item, answer) => {
  if (item.kind === "multi") {
    const picked = answer as number[];
    const exact = picked.length === item.key.length && item.key.every((k) => picked.includes(k));
    return exact ? item.points : 0;
  }
  if (item.kind === "numeric") {
    return Number(answer) === item.key ? item.points : 0;
  }
  return answer === item.key ? item.points : 0;
};

export const partialCreditFirstDraft: Rule = (item, answer) => {
  if (item.kind === "multi") {
    const picked = answer as number[];
    const hits = picked.filter((p) => item.key.includes(p)).length;
    return Math.round((item.points * hits * 100) / item.key.length) / 100;
  }
  if (item.kind === "numeric") {
    return Number(answer) === item.key ? item.points : 0;
  }
  return answer === item.key ? item.points : 0;
};

export const partialCreditRevised: Rule = (item, answer) => {
  if (item.kind === "multi") {
    const picked = [...new Set(answer as number[])];
    const hits = picked.filter((p) => item.key.includes(p)).length;
    const net = Math.max(0, hits - (picked.length - hits));
    return Math.round((item.points * net * 100) / item.key.length) / 100;
  }
  if (item.kind === "numeric") {
    return Number(answer) === item.key ? item.points : 0;
  }
  return answer === item.key ? item.points : 0;
};

export const thousandsSeparators: Rule = (item, answer) => {
  if (item.kind === "multi") {
    const picked = answer as number[];
    const exact = picked.length === item.key.length && item.key.every((k) => picked.includes(k));
    return exact ? item.points : 0;
  }
  if (item.kind === "numeric") {
    const text = String(answer).trim();
    const plain = /^\d{1,3}(,\d{3})+$/.test(text) ? text.replace(/,/g, "") : text;
    return plain !== "" && Number(plain) === item.key ? item.points : 0;
  }
  return answer === item.key ? item.points : 0;
};

export interface Change {
  id: string;
  title: string;
  request: string;
  agentSummary: string;
  touches: Item["kind"];
  rule: Rule;
}

export const changes: Change[] = [
  {
    id: "partial-credit",
    title: "Partial credit on select-all questions",
    request: "Teachers: a student who finds 2 of 3 right answers gets the same zero as a blank.",
    agentSummary: "Awards a share of the points for each correct choice selected. All existing tests pass.",
    touches: "multi",
    rule: partialCreditFirstDraft,
  },
  {
    id: "partial-credit-revised",
    title: "Partial credit, revised: wrong picks subtract",
    request: "Same teacher request, after the first draft failed its checks.",
    agentSummary: "Correct picks add, wrong picks subtract, never below zero. Duplicate picks count once.",
    touches: "multi",
    rule: partialCreditRevised,
  },
  {
    id: "thousands-separators",
    title: "Accept 1,500 as 1500 in number answers",
    request: "Support tickets: students typing a comma are marked wrong.",
    agentSummary: "Removes commas only when they sit where thousands separators belong.",
    touches: "numeric",
    rule: thousandsSeparators,
  },
];
