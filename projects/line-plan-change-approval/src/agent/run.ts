import Ajv from "ajv";
import type { Item } from "../domain/data";
import type { Proposal } from "../domain/rules";
import type { Step } from "../domain/session";
import { systemPrompt, userPrompt, type Exchange } from "./prompt";
import { STATES_A_TOTAL, TURN_SCHEMA, runTool, type Desk } from "./tools";

export interface Answer { text: string; tokensIn: number; tokensOut: number }
export interface Run {
  proposals: Proposal[]; note: string; steps: Step[]; toolCalls: number;
  replies: number; tokensIn: number; tokensOut: number; finished: boolean;
}
export const MAX_REPLIES = 8;

const checkTurn = new Ajv().compile(TURN_SCHEMA);

export function parseTurn(text: string): { calls?: { tool: string; input?: object }[]; note?: string } | null {
  try {
    const turn = JSON.parse(text.trim().replace(/^```(json)?\s*|\s*```$/g, ""));
    return checkTurn(turn) ? turn : null;
  } catch {
    return null;
  }
}

// A total the program did not work out is not passed on.
const withoutTotals = (note: string, request: string) =>
  note.split(/(?<=[.?!])\s+/)
    .filter((s) => !STATES_A_TOTAL.test(s) || (s.match(/\d+(\.\d+)?/g) ?? []).every((n) => request.includes(n)))
    .join(" ");

// The loop as a generator, so that a live model (recording) and a recorded one (the server) drive the same steps.
export function* turns(plan: Item[], request: string, sentence: boolean): Generator<{ system: string; user: string }, Run, Answer> {
  const desk: Desk = { plan, proposals: [] };
  const run: Run = { proposals: [], note: "", steps: [], toolCalls: 0, replies: 0, tokensIn: 0, tokensOut: 0, finished: false };
  const exchanges: Exchange[] = [];
  while (!run.finished && run.replies < MAX_REPLIES) {
    const answer = yield { system: systemPrompt(sentence), user: userPrompt(request, exchanges) };
    run.replies++;
    run.tokensIn += answer.tokensIn;
    run.tokensOut += answer.tokensOut;
    const turn = parseTurn(answer.text);
    if (!turn) {
      exchanges.push({ reply: answer.text, steps: [], error: "That was not one JSON object in the form asked for." });
    } else if (turn.calls) {
      const steps = turn.calls.map(({ tool, input = {} }) => ({ tool, input, output: runTool(desk, tool, input) }));
      run.toolCalls += steps.length;
      run.steps.push(...steps);
      exchanges.push({ reply: answer.text, steps });
    } else {
      run.finished = true;
      run.note = withoutTotals(turn.note!, request);
    }
  }
  run.proposals = desk.proposals;
  return run;
}
