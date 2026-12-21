import { contrast, diffTokens, suggestBump, THEMES, BASELINE } from "./tokens";

describe("contrast", () => {
  it("matches the WCAG reference values", () => {
    expect(contrast("#000000", "#ffffff")).toBeCloseTo(21, 1);
    expect(contrast("#777777", "#ffffff")).toBeCloseTo(4.48, 1);
  });
});

describe("diff and bump", () => {
  it("is none without changes and major when the gate fails", () => {
    expect(suggestBump(diffTokens(BASELINE, BASELINE), 0)).toBe("none");
    expect(suggestBump(diffTokens(BASELINE, THEMES.dark), 2)).toBe("major");
  });
  it("radius alone is a patch, a colour is minor", () => {
    expect(suggestBump(diffTokens(BASELINE, { ...BASELINE, radius: 4 }), 0)).toBe("patch");
    expect(suggestBump(diffTokens(BASELINE, THEMES.dark), 0)).toBe("minor");
  });
});
