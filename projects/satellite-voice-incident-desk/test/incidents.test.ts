import type { AddressInfo } from "node:net";
import { describe, expect, it } from "vitest";
import { createApp } from "../src/app.js";
import { diagnose, INCIDENTS, report, runIncident, sweep } from "../src/incidents.js";
import { NO_FIXES } from "../src/platform.js";
import { digest } from "../src/sip.js";

const fixed = (name: string) => ({ ...NO_FIXES, [name]: true });

describe.each(INCIDENTS)("$ticket $title", (incident) => {
  it("fails on a 1200 ms link and names its own fix", () => {
    const run = runIncident(incident.id, 1200);
    expect(run.outcome.ok).toBe(false);
    expect(run.finding?.fix).toBe(incident.fix);
    expect(run.finding?.evidence.length).toBeGreaterThan(0);
  });

  it("passes at every swept round trip with the fix on", () => {
    expect(sweep(incident.id, fixed(incident.fix)).filter((r) => !r.ok)).toEqual([]);
  });
});

it("does not reproduce the three link faults on an 80 ms link", () => {
  for (const id of ["double-call", "register-loop", "asleep-app"]) {
    expect(runIncident(id, 80).outcome.ok).toBe(true);
    expect(runIncident(id, 80).finding).toBeNull();
  }
});

it("opens one trunk leg per retransmitted copy without the fix", () => {
  const legs = runIncident("double-call", 1200).logs.filter((l) => l.event === "pstn.leg_created");
  expect(legs.length).toBe(2);
});

it("has nothing to diagnose without log lines", () => {
  expect(diagnose([])).toBeNull();
});

it("computes the RFC 2617 digest without qop", () => {
  // Inputs and response from the RFC 2069 section 2.4 example, password "CircleOfLife".
  expect(digest("Mufasa", "testrealm@host.com", "CircleOfLife", "GET", "/dir/index.html", "dcd98b7102dd2f0e8b11d0f600bfb0c093"))
    .toBe("1949323746fe6a43ef61f9606e7febea");
});

it("drafts a report with the sweep, and says so when a fault does not reproduce", () => {
  expect(report("asleep-app", 1200)).toContain("- 1800 ms: pass");
  expect(report("double-call", 80)).toContain("Not reproduced");
});

it("serves the page, a run and a refusal over HTTP", async () => {
  const server = createApp().listen(0);
  const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  try {
    expect((await fetch(`${base}/health`)).status).toBe(200);
    expect(await (await fetch(`${base}/`)).text()).toContain("<title>");
    const run = (await (await fetch(`${base}/api/run?incident=webhooks&rtt=600&fix=1`)).json()) as { outcome: { ok: boolean } };
    expect(run.outcome.ok).toBe(true);
    expect((await fetch(`${base}/api/run?incident=nope&rtt=600`)).status).toBe(400);
  } finally {
    server.close();
  }
});
