import { describe, expect, it } from "vitest";
import { answer, canResend, isCode, newChallenge, resend, spokenToDigits } from "./verification";

const T0 = 1_700_000_000_000;
const challenge = () => newChallenge("call-7", "402913", T0);

describe("codes", () => {
  it("accepts six digits and nothing else", () => {
    expect(isCode("402913")).toBe(true);
    expect(isCode("000999")).toBe(true);
    expect(isCode("40291")).toBe(false);
    expect(isCode("4029130")).toBe(false);
    expect(isCode("40291a")).toBe(false);
    expect(isCode("40 913")).toBe(false);
    expect(() => newChallenge("call-7", "12", T0)).toThrow("six digits");
  });

  it("starts with no wrong tries", () => {
    expect(challenge()).toEqual({ callId: "call-7", code: "402913", state: "asking", sentAt: T0, wrongTries: 0 });
  });

  it("understands spoken digits", () => {
    expect(spokenToDigits("four oh two, nine one three")).toBe("402913");
    expect(spokenToDigits("zero five six seven eight 4")).toBe("056784");
    expect(spokenToDigits("402-913.")).toBe("402913");
  });
});

describe("answers", () => {
  it("verifies the right code", () => {
    const verified = answer(challenge(), "four zero two nine one three", T0 + 10_000);
    expect(verified.state).toBe("verified");
    expect(answer(verified, "111111", T0 + 11_000)).toBe(verified);
  });

  it("locks at the third wrong try", () => {
    const first = answer(challenge(), "111111", T0 + 1_000);
    expect(first).toMatchObject({ state: "asking", wrongTries: 1 });
    const second = answer(first, "222222", T0 + 2_000);
    expect(second).toMatchObject({ state: "asking", wrongTries: 2 });
    const third = answer(second, "333333", T0 + 3_000);
    expect(third).toMatchObject({ state: "locked", wrongTries: 3 });
    expect(answer(third, "402913", T0 + 4_000)).toBe(third);
  });

  it("expires after exactly two minutes", () => {
    expect(answer(challenge(), "402913", T0 + 119_999).state).toBe("verified");
    expect(answer(challenge(), "402913", T0 + 120_000).state).toBe("expired");
  });
});

describe("sending the code again", () => {
  it("waits thirty seconds", () => {
    expect(canResend(challenge(), T0 + 29_999)).toBe(false);
    expect(canResend(challenge(), T0 + 30_000)).toBe(true);
  });

  it("never for a locked or verified caller", () => {
    expect(canResend({ ...challenge(), state: "locked" }, T0 + 60_000)).toBe(false);
    expect(canResend({ ...challenge(), state: "verified" }, T0 + 60_000)).toBe(false);
    expect(canResend({ ...challenge(), state: "expired" }, T0 + 60_000)).toBe(true);
  });

  it("keeps the count of wrong tries", () => {
    const tried = answer(challenge(), "111111", T0 + 1_000);
    expect(resend(tried, "555555", T0 + 1_500)).toBe(tried);
    expect(resend(tried, "555555", T0 + 40_000)).toEqual({
      callId: "call-7", code: "555555", state: "asking", sentAt: T0 + 40_000, wrongTries: 1,
    });
  });
});
