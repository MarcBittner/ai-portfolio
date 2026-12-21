import { money, outcomeTone, shortTime, statusLabel, statusTone } from "./format";

describe("format helpers", () => {
  it("maps statuses to labels and tones", () => {
    expect(statusLabel("scheduled")).toBe("Scheduled");
    expect(statusLabel("not_eligible")).toBe("Not eligible");
    expect(statusLabel("integration_failed")).toBe("Integration failed");
    expect(statusLabel("mystery")).toBe("mystery");
    expect(statusTone("scheduled")).toBe("success");
    expect(statusTone("not_eligible")).toBe("warning");
    expect(statusTone("integration_failed")).toBe("error");
  });

  it("formats money amounts", () => {
    expect(money("450")).toBe("$450.00");
    expect(money("90.5")).toBe("$90.50");
    expect(money("")).toBe("—");
  });

  it("treats ok, retry and failed outcomes differently", () => {
    expect(outcomeTone("ok")).toBe("success");
    expect(outcomeTone("retry")).toBe("warning");
    expect(outcomeTone("failed")).toBe("error");
  });

  it("keeps an unparseable timestamp readable", () => {
    expect(shortTime("not-a-date")).toBe("not-a-date");
    expect(shortTime("")).toBe("");
  });
});
