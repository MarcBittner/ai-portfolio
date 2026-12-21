import type { App } from "./app.ts";

export interface Check {
  name: string;
  expect: string;
  got: string;
  pass: boolean;
}

/**
 * Shared conformance suite: any service built on this middleware chain runs the same checks,
 * so a new service proves auth, IAM, rate limiting and caching before it ships.
 */
export async function runConformance(makeApp: () => App, keys: { free: string; pro: string }): Promise<Check[]> {
  const out: Check[] = [];
  const add = (name: string, expect: string, got: string) => out.push({ name, expect, got, pass: expect === got });

  const a = makeApp();
  add("no key is rejected", "401", String((await a.call("GET", "/v1/geocode", undefined, "q=nyc")).status));
  add("wrong key is rejected", "401", String((await a.call("GET", "/v1/geocode", "nope", "q=nyc")).status));
  add("free plan cannot export", "403", String((await a.call("POST", "/v1/export", keys.free, "q=nyc")).status));
  add("pro plan blocked on restricted place", "403", String((await a.call("GET", "/v1/geocode", keys.pro, "q=restricted-site")).status));
  const first = await a.call("GET", "/v1/geocode", keys.pro, "q=flatiron");
  const second = await a.call("GET", "/v1/geocode", keys.pro, "q=flatiron");
  add("first read is a cache miss", "miss", first.headers["X-Cache"] ?? "none");
  add("repeat read is a cache hit", "hit", second.headers["X-Cache"] ?? "none");

  const b = makeApp();
  const codes: number[] = [];
  for (let i = 0; i < 8; i++) codes.push((await b.call("GET", "/v1/geocode", keys.free, "q=nyc")).status);
  add("free plan: calls 1-5 pass", "200", String(codes.slice(0, 5).every((c) => c === 200) ? 200 : codes.join(",")));
  const limited = await b.call("GET", "/v1/geocode", keys.free, "q=nyc");
  add("free plan: call over the limit gets 429", "429", String(limited.status));
  add("429 carries Retry-After", "yes", limited.headers["Retry-After"] ? "yes" : "no");
  add("other tenant is unaffected by a limited one", "200", String((await b.call("GET", "/v1/geocode", keys.pro, "q=nyc")).status));

  const c = makeApp();
  await Promise.all(Array.from({ length: 6 }, () => c.call("GET", "/v1/geocode", keys.pro, "q=same-place")));
  add("6 concurrent identical reads cause 1 upstream call", "1", String(c.upstream.calls));
  return out;
}
