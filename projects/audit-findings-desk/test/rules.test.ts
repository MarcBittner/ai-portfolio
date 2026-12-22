import { describe, expect, it } from "vitest";
import { assist, check, rulesDraft, type Past } from "../src/server/assist.js";
import { redact } from "../src/server/redact.js";
import { move, severity } from "../src/server/rules.js";

const notes = "Vault.sol withdraw() makes an external call before updating the balance, so it can be re-entered.";

describe("rules", () => {
  it("computes severity from impact and likelihood", () => {
    expect(severity("critical", "high")).toBe("critical");
    expect(severity("critical", "low")).toBe("medium");
    expect(severity("high", "low")).toBe("low");
  });
  it("never lets the author publish", () => {
    expect(move("publish", "in_review", { id: 2, role: "reviewer" }, 2)).toMatchObject({ code: 403 });
    expect(move("publish", "in_review", { id: 3, role: "reviewer" }, 2)).toEqual({ to: "published" });
    expect(move("publish", "draft", { id: 3, role: "reviewer" }, 2)).toMatchObject({ code: 409 });
  });
});

describe("secrets", () => {
  it("removes keys and recovery phrases", () => {
    const key = "0x" + "ab12".repeat(16);
    const out = redact(`key ${key} seed: ${"word ".repeat(11)}last and https://eth-mainnet.g.alchemy.com/v2/abc123`);
    expect(out.text).not.toContain(key);
    expect(out.text).not.toContain("word word");
    expect(out.text).not.toContain("abc123");
    expect(out.removed).toHaveLength(3);
  });
});

describe("model output", () => {
  const good = { title: "Reentrancy in withdraw", contract: "Vault.sol", function_name: "withdraw()", impact: "critical", likelihood: "high",
    description: "withdraw() calls out before it updates the balance.", recommendation: "Update the balance before the call." };
  it("accepts a reply that stays inside the notes", () => {
    expect(check("```json\n" + JSON.stringify(good) + "\n```", notes)).toMatchObject({ draft: { function_name: "withdraw" } });
  });
  it("rejects an invented function and prose", () => {
    expect(check(JSON.stringify({ ...good, function_name: "mint" }), notes)).toHaveProperty("problem");
    expect(check("Sure, here is the finding.", notes)).toHaveProperty("problem");
  });
  it("falls back to rules and keeps other clients out of the prompt", async () => {
    const past: Past[] = [{ id: 1, title: "Secret other", recommendation: "x", client: "B", same_client: false }];
    let prompt = "";
    const out = await assist(notes, redact(notes), past, async (_s, p) => { prompt = p; return { text: "no", label: "m" }; });
    expect(prompt).not.toContain("Secret other");
    expect(out.source).toBe("Rules draft (no model)");
    expect(out.draft).toEqual(rulesDraft(notes));
  });
});
