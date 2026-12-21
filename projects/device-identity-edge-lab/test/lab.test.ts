import { test } from "node:test";
import assert from "node:assert/strict";
import { customerToken, edgeConfig, identify, routeFor, EDGE_PLATFORMS } from "../src/edge.ts";
import { baselineRules, scenarioRules } from "../src/policy.ts";
import { regressions, simulate } from "../src/sim.ts";

test("per-customer path is stable, distinct per customer and secret", () => {
  assert.equal(customerToken("a-bank", "s"), customerToken("a-bank", "s"));
  assert.notEqual(customerToken("a-bank", "s"), customerToken("b-bank", "s"));
  assert.notEqual(customerToken("a-bank", "s"), customerToken("a-bank", "t"));
});

test("route only resolves this customer's own token", () => {
  const t = customerToken("a-bank", "s");
  assert.equal(routeFor(`/p/${t}/identify`, "a-bank", "s")?.kind, "identify");
  assert.equal(routeFor(`/p/${customerToken("b-bank", "s")}/identify`, "a-bank", "s"), null);
  assert.equal(routeFor(`/p/${t}/other`, "a-bank", "s"), null);
});

test("every platform config embeds the customer's path and strips the cookie Domain", () => {
  const t = customerToken("a-bank", "s");
  for (const p of EDGE_PLATFORMS) {
    const c = edgeConfig(p, "a-bank", "s");
    assert.ok(c.includes(`/p/${t}/sdk.js`), p);
    assert.ok(/Domain|cookie_domain/i.test(c) || p === "lambda-edge", p);
  }
});

test("identify keeps a valid cookie id, ignores a forged hint, adds Partitioned only for CHIPS", () => {
  const mint = () => "did_aaaaaaaaaaaaaaaaaaaa";
  const kept = identify("_did=did_bbbbbbbbbbbbbbbbbbbb", null, "first-party", mint);
  assert.equal(kept.id, "did_bbbbbbbbbbbbbbbbbbbb");
  assert.equal(kept.isNew, false);
  assert.equal(identify(undefined, "<script>", "first-party", mint).id, "did_aaaaaaaaaaaaaaaaaaaa");
  assert.equal(identify(undefined, "did_cccccccccccccccccccc", "first-party", mint).id, "did_cccccccccccccccccccc");
  assert.ok(!kept.setCookie.includes("Partitioned"));
  const chips = identify(undefined, null, "chips", mint).setCookie;
  assert.ok(chips.includes("Partitioned") && chips.includes("SameSite=None") && chips.includes("Secure"));
});

test("simulation is deterministic and safari needs the proxy to keep ids", () => {
  const a = simulate(baselineRules());
  const b = simulate(baselineRules());
  assert.deepEqual(a, b);
  const f = (br: string, m: string) => a.find((c) => c.browser === br && c.mode === m)!;
  assert.ok(f("safari", "proxy-first-party").churnPct < f("safari", "first-party-js").churnPct);
  assert.ok(f("safari", "third-party").churnPct > 50);
});

test("a Safari server-cookie cap raises alerts for the proxy modes only", () => {
  const base = simulate(baselineRules());
  const cur = simulate(scenarioRules("safari-server-cookie-cap")!);
  const alerts = regressions(base, cur);
  assert.ok(alerts.length > 0);
  assert.ok(alerts.every((x) => (x.browser === "safari" || x.browser === "ios-webview") && x.mode.startsWith("proxy")));
  assert.deepEqual(regressions(base, base), []);
});
