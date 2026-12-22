import { describe, expect, it } from "vitest";
import { createApp } from "../src/app";
import { brief, problem } from "../src/brief";
import { ACCOUNTS } from "../src/data";
import { forecast, nextActions, productSignals, scorecard, structureDeal, suggestedCommit } from "../src/rules";

const get = (id: string) => ACCOUNTS.find((a) => a.id === id)!;
const post = (path: string, body: unknown, chat = async () => ({ text: "", label: "" })) =>
  createApp(chat).request(path, { method: "POST", body: JSON.stringify(body) });

describe("next actions", () => {
  it("puts a usage drop first", () => {
    expect(nextActions(get("meridian"))[0].kind).toBe("Risk");
    expect(scorecard(get("meridian")).health).toBe("At risk");
  });
  it("asks for an early renewal when usage runs ahead of commit", () => {
    expect(nextActions(get("quillon")).some((x) => x.text.includes("early renewal"))).toBe(true);
  });
});

describe("forecast and deal", () => {
  it("rises when a blocker is cleared", () => {
    expect(forecast(get("atlas"), 3, ["at-legal"])[2]).toBeGreaterThan(forecast(get("atlas"), 3)[2]);
  });
  it("flags an over-commit and names the approvers", () => {
    const d = structureDeal(get("atlas"), { years: 3, annualCommit: 5_000_000, discount: 30, ramp: true });
    expect(d.fit).toBe("Over-committed");
    expect(d.approvals.map((x) => x.who)).toEqual(["Deal Desk", "Finance", "Legal", "Finance"]);
  });
  it("keeps the total when ramped", () => {
    const t = { years: 3, annualCommit: 1_000_000, discount: 10 };
    expect(structureDeal(get("harbor"), { ...t, ramp: true }).totalCommit).toBe(3_000_000);
  });
  it("suggests a commit the forecast covers", () => {
    for (const a of ACCOUNTS) {
      const t = { years: 3, discount: 15, ramp: false };
      expect(structureDeal(a, { ...t, annualCommit: suggestedCommit(a, t) }).fit).not.toBe("Over-committed");
    }
  });
});

describe("product signals", () => {
  it("ranks by spend waiting and drops cleared asks", () => {
    const all = productSignals(ACCOUNTS);
    expect(all.map((s) => s.waiting)).toEqual([...all.map((s) => s.waiting)].sort((a, b) => b - a));
    expect(productSignals(ACCOUNTS, ["nw-do"]).length).toBe(all.length - 1);
  });
});

describe("briefing", () => {
  it("rejects a figure that is not in the facts", () => {
    expect(problem("Harbor saves 40% next year.", "Harbor", ["Account: Harbor"])).toContain("40%");
  });
  it("falls back to the standard opening when the model fails", async () => {
    const r = await brief(get("harbor"), [], "", async () => { throw new Error("down"); });
    expect(r.source).toBe("Standard opening (no model)");
    expect(r.text).toContain("Harbor Bank Technology");
  });
});

describe("api", () => {
  it("serves the portfolio", async () => {
    const res = await post("/api/portfolio", {});
    expect((await res.json()).accounts).toHaveLength(ACCOUNTS.length);
  });
  it("refuses bad deal terms", async () => {
    expect((await post("/api/accounts/atlas/deal", { years: 9 })).status).toBe(400);
  });
});
