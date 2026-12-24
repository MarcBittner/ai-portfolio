import { decisionName } from "./logic";
import type { Decision } from "./types";

const SIGN: Record<Decision, string> = { scale: "✓", queue: "→", fix: "!", test: "?", stop: "✕" };

export function Badge({ decision }: { decision: Decision }) {
  return <span className={`badge ${decision}`}><i aria-hidden="true">{SIGN[decision]}</i>{decisionName(decision)}</span>;
}
