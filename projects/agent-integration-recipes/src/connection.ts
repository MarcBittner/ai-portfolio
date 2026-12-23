/** The layer between an agent's tool call and the business API: refresh once on 401, wait and retry on 429, stop and ask on a revoked grant. */
import { ApiError, PROVIDERS, Provider, ProviderWorld } from "./providers.js";

export type Kind = "ok" | "expired" | "refreshed" | "rate_limited" | "reconnect";
export interface Step { provider: Provider; kind: Kind; text: string }

export class ReconnectNeeded extends Error {
  constructor(public provider: Provider) {
    super(`${PROVIDERS[provider].label} access was removed. Ask the user to connect it again.`);
  }
}

export async function call(
  world: ProviderWorld, provider: Provider, op: string, args: Record<string, string>, log: (s: Step) => void,
  sleep: (ms: number) => Promise<void> = (ms) => new Promise((r) => setTimeout(r, ms)),
): Promise<unknown> {
  const name = PROVIDERS[provider].label;
  let token = world.grants.get(provider)!.access;
  let refreshed = false;
  for (let attempt = 1; attempt <= 4; attempt++) {
    try {
      const result = world.request(provider, token, op, args);
      log({ provider, kind: "ok", text: `${name} answered 200` });
      return result;
    } catch (e) {
      if (!(e instanceof ApiError)) throw e;
      if (e.status === 429) {
        log({ provider, kind: "rate_limited", text: `${name} answered 429. Waiting ${e.retryAfterMs} ms, as the API asked, then retrying` });
        await sleep(e.retryAfterMs);
      } else if (e.status === 401 && !refreshed) {
        log({ provider, kind: "expired", text: `${name} answered 401: the access token has expired` });
        try {
          const g = world.refresh(provider, world.grants.get(provider)!.refresh);
          token = g.access;
          refreshed = true;
          log({ provider, kind: "refreshed", text: `Traded the refresh token for a new pair (version ${g.version}) and retrying` });
        } catch {
          log({ provider, kind: "reconnect", text: `${name} refused the refresh: the user removed access. Stopping here` });
          throw new ReconnectNeeded(provider);
        }
      } else throw e;
    }
  }
  throw new Error(`${name} is still rate limiting after 4 tries`);
}
