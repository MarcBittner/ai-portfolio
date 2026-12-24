import { describe, expect, it } from "vitest";
import { answerProblem } from "../src/answer.js";
import { evaluate } from "../src/eval.js";
import { parseModelFields, readByRules } from "../src/extract.js";
import { CLAUSES, PARTICIPANTS } from "../src/plan.js";
import { redact } from "../src/redact.js";
import { check, maxLoan } from "../src/rules.js";

const who = (id: string) => PARTICIPANTS.find((p) => p.id === id)!;

describe("masking", () => {
  it("masks identifiers and keeps the amount", () => {
    const r = redact("Loan of $12,000. SSN 900-12-4471, a.b@example.com, 415-555-0142, account 4400129981");
    expect(r.text).toBe("Loan of $12,000. SSN [ssn], [email], [phone], account [account number]");
  });
});

describe("plan terms", () => {
  it("reduces the $50,000 cap by last year's repaid balance", () => {
    expect(maxLoan(who("P-1102"))).toBe(20000);
    expect(maxLoan(who("P-1041"))).toBe(31200);
  });
  it("does not read 401k as an amount", () => {
    expect(readByRules("I want to withdraw from my 401k").amount).toBeNull();
  });
  it("withholds 20% on cash only", () => {
    const grace = who("P-1264");
    expect(check(grace, readByRules("I left the company, cash please"), "cash").withheld).toBe(10840);
    expect(check(grace, readByRules("I left the company, roll it over"), "").withheld).toBe(0);
  });
});

describe("model replies", () => {
  it("rejects an amount the participant never wrote", () => {
    expect(parseModelFields('{"type":"loan","amount":9000}', "a $900 loan")).toHaveProperty("problem");
    expect(parseModelFields('{"type":"loan","amount":900}', "a $900 loan")).toHaveProperty("fields");
  });
  it("rejects an answer with an unknown section or a new number", () => {
    const found = CLAUSES.filter((c) => c.id === "7.2").map((c) => ({ ...c, score: 1 }));
    expect(answerProblem("The smallest loan is $1,000 [7.2].", found)).toBeNull();
    expect(answerProblem("NOT IN PLAN.", found)).toBeNull();
    expect(answerProblem("The smallest loan is $500 [7.2].", found)).toContain("500");
    expect(answerProblem("The smallest loan is $1,000 [9.9].", found)).toContain("9.9");
  });
});

describe("eval gate", () => {
  it("keeps the keyword reader at its baseline with nothing wrongly ready", () => {
    const r = evaluate();
    expect(r.failures).toEqual([]);
    expect(r.unsafe).toBe(0);
  });
});
