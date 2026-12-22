import { CHILD, EVENTS, PROTECTED, TODAY, calendar, label, type Calendar } from "./family.js";
import { report } from "./eval.js";
import { draft, type Chat } from "./model.js";
import { checkSwap, noteFor, type Check } from "./plan.js";
import { blame, prototypeReader, REASONS } from "./reader.js";

export interface Swap {
  id: number;
  message: string;
  give: string;
  take: string | null;
  note: string;
  edited: boolean;
  status: "waiting" | "accepted" | "declined";
}

export interface State {
  today: string;
  child: string;
  calendar: Calendar;
  events: Record<string, string>;
  protected: Record<string, string>;
  requests: Swap[];
  log: string[];
  drafts: number;
}

export function fresh(): State {
  return { today: TODAY, child: CHILD, calendar: calendar(), events: EVENTS, protected: PROTECTED, requests: [], log: [], drafts: 0 };
}

export interface Result {
  status: number;
  body: unknown;
}

const text = (v: unknown, max: number) => (typeof v === "string" ? v.slice(0, max) : "");
const night = (s: State, v: unknown) => (typeof v === "string" && v in s.calendar ? v : null);
const blocked = (checks: Check[]) => checks.some((c) => c.level === "block");

function note(s: State, line: string) {
  s.log = [line, ...s.log].slice(0, 30);
}

export function createApp(chat?: Chat) {
  let state = fresh();

  async function handle(method: string, path: string, body: Record<string, unknown>, visitor = ""): Promise<Result> {
    const route = `${method} ${path}`;
    if (route === "GET /api/state") return { status: 200, body: state };
    if (route === "GET /api/eval") return { status: 200, body: report() };
    if (route === "POST /api/reset") {
      state = fresh();
      return { status: 200, body: state };
    }
    if (route === "POST /api/draft") {
      const message = text(body.message, 600).trim();
      if (!message) return { status: 400, body: { error: "Write a message first." } };
      const drafted = await draft(message, state.calendar, visitor, chat);
      const { give, take, reason } = drafted.reading;
      const written = noteFor(give, take, reason);
      state.drafts++;
      return {
        status: 200,
        body: { ...drafted, note: written, checks: checkSwap(state.calendar, give, take, written), removed: blame(message), prototype: prototypeReader(message) },
      };
    }
    if (route === "POST /api/check") {
      const give = night(state, body.give);
      const take = night(state, body.take);
      const reason = REASONS.map(([r]) => r).find((r) => r === body.reason) ?? "";
      const written = typeof body.note === "string" ? text(body.note, 500) : noteFor(give, take, reason);
      return { status: 200, body: { note: written, checks: checkSwap(state.calendar, give, take, written) } };
    }
    if (route === "POST /api/send") {
      const give = night(state, body.give);
      const take = night(state, body.take);
      const written = text(body.note, 500);
      const checks = checkSwap(state.calendar, give, take, written);
      if (!give || blocked(checks)) return { status: 422, body: { error: "Fix the blocked checks before sending.", checks } };
      if (state.requests.some((r) => r.status === "waiting" && r.give === give)) {
        return { status: 409, body: { error: `A request for ${label(give)} is already waiting for Sam.` } };
      }
      const swap: Swap = { id: state.requests.length + 1, message: text(body.message, 600), give, take, note: written, edited: body.edited === true, status: "waiting" };
      state.requests = [...state.requests, swap].slice(-20);
      note(state, `Dana reviewed and sent request ${swap.id} for ${label(give)}.`);
      return { status: 200, body: state };
    }
    if (route === "POST /api/answer") {
      const swap = state.requests.find((r) => r.id === body.id && r.status === "waiting");
      if (!swap) return { status: 404, body: { error: "That request is no longer waiting." } };
      if (body.accept === true) {
        if (blocked(checkSwap(state.calendar, swap.give, swap.take, swap.note))) {
          return { status: 409, body: { error: "The calendar changed since this was sent. Decline it and ask again." } };
        }
        state.calendar = { ...state.calendar, [swap.give]: "sam", ...(swap.take ? { [swap.take]: "dana" } : {}) };
        swap.status = "accepted";
        note(state, `Sam accepted request ${swap.id}. Calendar updated: Sam has ${label(swap.give)}${swap.take ? `, Dana has ${label(swap.take)}` : ""}.`);
      } else {
        swap.status = "declined";
        note(state, `Sam declined request ${swap.id}. The calendar did not change.`);
      }
      return { status: 200, body: state };
    }
    return { status: 404, body: { error: "Not found" } };
  }

  return handle;
}
