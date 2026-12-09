import { client, mcpTools, routes } from "./codegen.js";
import { compileConsumers } from "./compile.js";
import { diff, lint } from "./diff.js";
import { load, parseDoc } from "./spec.js";

export function runGate(baseText: string, headText: string) {
  const base = load(parseDoc(baseText));
  const head = load(parseDoc(headText));
  const changes = diff(base, head);
  const generated = client(head);
  const errors = compileConsumers(generated);
  const breaking = changes.filter((c) => c.severity === "breaking").length;
  const known = new Set(lint(base));
  const newLint = lint(head).filter((l) => !known.has(l));
  return {
    verdict: breaking || errors.length || newLint.length ? ("BLOCK" as const) : ("PASS" as const),
    breaking,
    changes,
    lint: newLint,
    errors,
    brokenTeams: [...new Set(errors.map((e) => e.team))],
    artifacts: { client: generated, routes: routes(head), tools: mcpTools(head) },
  };
}
export type GateResult = ReturnType<typeof runGate>;
