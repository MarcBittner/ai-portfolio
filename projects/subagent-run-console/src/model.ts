import { Run } from "./engine";
import { AgentName, Ask, Draft } from "./types";

/** List prices in USD per million tokens for the two simulated routes; used only to meter the run. */
export const ROUTES = {
  primary: { name: "primary-large", inPerM: 3, outPerM: 15, ms: 900 },
  backup: { name: "backup-small", inPerM: 0.8, outPerM: 4, ms: 600 },
};

const tokens = (s: string) => Math.ceil(s.length / 4);

/**
 * The single layer every model call goes through: routing, failover, cost metering and recording.
 * Decisions come from deterministic code standing in for the model; only `ask`, when set, reaches a
 * real model, and the caller must validate what it returns.
 */
export async function modelCall<T>(
  run: Run,
  agent: AgentName,
  prompt: string,
  stand: () => T,
  opts: { outage?: boolean; ask?: Ask; real?: { system: string; user: string; maxTokens: number } } = {},
): Promise<{ value: T; draft: Draft | null }> {
  const key = `${agent}/model`;
  const route = opts.outage ? ROUTES.backup : ROUTES.primary;
  if (opts.outage && !run.recorded(key)) {
    run.log({ agent, kind: "fallback", text: `${ROUTES.primary.name} answered 503; routed to ${ROUTES.backup.name}` }, 400);
  }
  let draft: Draft | null = null;
  const recorded = run.recorded(key);
  if (!recorded && run.mode === "live" && opts.ask && opts.real) {
    try {
      draft = await opts.ask(opts.real.system, opts.real.user, opts.real.maxTokens);
    } catch (e) {
      draft = { text: "", tier: "unavailable", label: (e as Error).message };
    }
  }
  const value = stand();
  const cost = (tokens(prompt) * route.inPerM + tokens(JSON.stringify(value)) * route.outPerM) / 1_000_000;
  const saved = await run.step(key, { agent, kind: "model", text: `Model call via ${route.name}`, costUsd: cost }, route.ms, () => ({ value, draft }));
  return saved;
}
