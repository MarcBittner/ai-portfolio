import { describe, expect, it } from "vitest";
import { backoffMs, readNoteByRules, reviewReasons, validateModelReading } from "../src/domain.js";
import { runEval } from "../src/evalset.js";
import { readNote } from "../src/llm.js";
import { callPayer, PayerError, VISITS } from "../src/payer.js";

describe("backoff", () => {
  it("doubles, adds jitter and honours Retry-After", () => {
    expect(backoffMs(1, 0, () => 0)).toBe(1000);
    expect(backoffMs(3, 0, () => 0)).toBe(4000);
    expect(backoffMs(3, 0, () => 1)).toBe(5000);
    expect(backoffMs(1, 3000, () => 0)).toBe(3000);
    expect(backoffMs(20, 0, () => 0)).toBe(30000);
  });
});

describe("decision", () => {
  const byRef = (ref: string) => VISITS.find((v) => v.ref === ref)!.response;
  it("clears a clean response", () => expect(reviewReasons(byRef("V-1001"))).toEqual([]));
  it("flags a missing referral", () => expect(reviewReasons(byRef("V-1003"))).toEqual(["Referral required, none on file"]));
  it("flags an exhausted benefit", () => expect(reviewReasons(byRef("V-1008"))[0]).toContain("Visit limit reached"));
  it("flags a conflict between field and note", () => {
    expect(reviewReasons({ ...byRef("V-1002"), visitLimit: 8 })[0]).toContain("conflicts");
  });
  it("reads a negated requirement as not required", () => {
    expect(readNoteByRules("No referral or prior authorization needed.")).toMatchObject({
      referralRequired: false,
      priorAuthRequired: false,
    });
  });
});

describe("model output is checked by code", () => {
  const note = "A physician referral is required. Limit of 6 visits per plan year.";
  it("accepts quoted claims", () => {
    const { reading, rejected } = validateModelReading(note, {
      referralRequired: true, referralQuote: "A physician referral is required",
      visitLimit: 6, visitLimitQuote: "Limit of 6 visits per plan year.",
    });
    expect(rejected).toEqual([]);
    expect(reading).toMatchObject({ referralRequired: true, visitLimit: 6 });
  });
  it("rejects an invented quote and a wrong number", () => {
    const { reading, rejected } = validateModelReading(note, {
      priorAuthRequired: true, priorAuthQuote: "Prior authorization is required",
      visitLimit: 60, visitLimitQuote: "Limit of 6 visits per plan year.",
    });
    expect(rejected).toHaveLength(2);
    expect(reading).toMatchObject({ priorAuthRequired: false, visitLimit: null });
  });
  it("falls back to rules and says so when the model is down", async () => {
    process.env.LLM_GATEWAY_URL = "http://gateway.invalid";
    const out = await readNote(note, "t", (async () => new Response("", { status: 503 })) as typeof fetch);
    expect(out.source).toBe("rules");
    expect(out.label).toContain("503");
  });
});

describe("payer faults", () => {
  it("a bad member id is not retryable", () => {
    try {
      callPayer("V-1009", 1, 1);
      expect.unreachable();
    } catch (e) {
      expect((e as PayerError).retryable).toBe(false);
    }
  });
});

it("eval gate: no missed requirement", () => {
  expect(runEval().missedRequirements).toBe(0);
});
