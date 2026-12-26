import { existsSync } from "node:fs";
import fastifyStatic from "@fastify/static";
import Fastify from "fastify";
import { type Call, check, outcome, play, replay, runSuite, takeTurn, toolTable, visible } from "../call/engine.js";
import { RULE_TEXT } from "../call/guard.js";
import { SCENARIOS } from "../call/scenarios.js";
import { ASKS, ENDS, FAULTS, type Fault, RULES, type Rule, TOOLS, type Turn } from "../call/types.js";
import { connected, planner } from "./model.js";

const MAX_TURNS = 40;
const line = { type: "string", minLength: 1, maxLength: 300, pattern: "\\S" };
const setting = {
  fault: { type: "string", enum: [...FAULTS] },
  rules: { type: "array", maxItems: RULES.length, items: { type: "string", enum: [...RULES] } },
};
const turnList = (maxItems: number) => ({
  type: "array", maxItems,
  items: {
    type: "object", additionalProperties: false, required: ["line", "proposals", "by"],
    properties: {
      line, by: { type: "string", enum: ["model", "script"] }, why: { type: "string", maxLength: 200 },
      proposals: {
        type: "array", maxItems: 8,
        items: {
          type: "object", additionalProperties: false, required: ["kind"],
          properties: {
            kind: { type: "string", enum: ["say", "tool"] }, text: { type: "string", maxLength: 500 }, slot: { type: "string", maxLength: 10 },
            asks: { type: "string", enum: [...ASKS] }, end: { type: "string", enum: [...ENDS] }, tool: { type: "string", enum: [...TOOLS] },
          },
          oneOf: [{ required: ["text", "asks"], properties: { kind: { const: "say" } } }, { required: ["tool"], properties: { kind: { const: "tool" } } }],
        },
      },
    },
  },
});
const turnBody = {
  type: "object", additionalProperties: false, required: ["turns", "line", "fault", "rules"],
  properties: {
    ...setting, line,
    turns: turnList(MAX_TURNS - 1),
  },
};
const logBody = {
  type: "object", additionalProperties: false, required: ["turns", "fault", "rules"],
  properties: { ...setting, turns: turnList(MAX_TURNS) },
};
const playBody = {
  type: "object", additionalProperties: false, required: ["lines", "fault", "rules"],
  properties: { ...setting, lines: { type: "array", maxItems: MAX_TURNS, items: line } },
};

function view(call: Call, turns: Turn[]) {
  const off = play(turns.map((t) => t.line), call.fault, new Set());
  const s = call.state;
  return {
    turns, steps: call.steps, checks: check(call), outcome: outcome(s), ended: s.end !== null, tools: toolTable(call), visible: visible(call),
    calendar: s.calendar, tasks: s.tasks, speaker: s.speaker, proven: s.proven,
    unguarded: { steps: off.steps.filter((x) => x.kind !== "tool"), checks: check(off), calendar: off.state.calendar },
  };
}

export function build(webDir?: string) {
  const app = Fastify({ bodyLimit: 200_000, ajv: { customOptions: { allErrors: false, strict: false } } });

  app.setErrorHandler((e: { statusCode?: number; validation?: { instancePath: string }[] }, _req, reply) => {
    const code = e.statusCode ?? 500;
    if (code >= 500) return reply.code(500).send({ error: "Something went wrong on the server. Start the call again." });
    const at = e.validation?.[0]?.instancePath ?? "";
    const text = code === 413 ? "That is too much text for one call."
      : /line/.test(at) ? "Write one line of 1 to 300 characters."
        : /^\/turns$/.test(at) ? `A call here has at most ${MAX_TURNS} lines. Start a new one.` : "The server could not read that request. Start the call again.";
    return reply.code(code === 413 ? 413 : 422).send({ error: text });
  });
  app.setNotFoundHandler((req, reply) => (req.method === "GET" && req.url !== "/" && !req.url.startsWith("/api")
    ? reply.redirect("/") : reply.code(404).send({ error: "There is nothing at this address." })));
  app.addHook("onSend", async (req, reply) => {
    if (req.url.startsWith("/api") || req.url === "/") reply.header("cache-control", "no-store");
  });

  app.get("/health", async () => ({ status: "ok" }));
  app.get("/api/setup", async () => ({
    model: connected(), rules: RULES.map((id) => ({ id, text: RULE_TEXT[id] })),
    scenarios: SCENARIOS.map(({ id, title, fault, lines, expect }) => ({ id, title, fault, lines, expect })),
  }));

  app.post<{ Body: { lines: string[]; fault: Fault; rules: Rule[] } }>("/api/play", { schema: { body: playBody } }, async (req) => {
    const { lines, fault, rules } = req.body;
    const call = play(lines, fault, new Set(rules));
    return view(call, call.turns.map((t) => ({ ...t, why: "known calls and replays use it" })));
  });

  // A reload shows the call as it was, with the words that were really said.
  app.post<{ Body: { turns: Turn[]; fault: Fault; rules: Rule[] } }>("/api/log", { schema: { body: logBody } }, async (req) =>
    view(replay(req.body.turns, req.body.fault, new Set(req.body.rules)), req.body.turns));

  // The page sends the log and the server rebuilds the call from it, so a restart in mid-call loses nothing.
  app.post<{ Body: { turns: Turn[]; line: string; fault: Fault; rules: Rule[] } }>("/api/turn", { schema: { body: turnBody } }, async (req, reply) => {
    const { turns, line: text, fault, rules } = req.body;
    const call = replay(turns, fault, new Set(rules));
    if (call.state.end) return reply.code(409).send({ error: "This call has ended. Start a new one." });
    const p = planner();
    const proposals = await takeTurn(call, text, p.choose);
    return view(call, [...turns, { line: text, proposals, ...p.used() }]);
  });

  app.post("/api/suite", async () => runSuite());

  if (webDir && existsSync(webDir)) app.register(fastifyStatic, { root: webDir });
  return app;
}
