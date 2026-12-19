import { ago, kb, money, shortDate } from "./format";
import { rate } from "./vitals";

describe("format", () => {
  it("formats money, dates and sizes", () => {
    expect(money(1268)).toBe("$1,268k");
    expect(shortDate("2026-12-30")).toBe("Dec 30");
    expect(kb(512)).toBe("512 B");
    expect(kb(2048)).toBe("2.0 KB");
    expect(kb(193000)).toBe("188 KB");
    expect(ago(500)).toBe("just now");
    expect(ago(30000)).toBe("30 s ago");
    expect(ago(300000)).toBe("5 min ago");
  });

  it("rates web vitals against the published thresholds", () => {
    expect(rate("lcp", 1200)).toBe("good");
    expect(rate("lcp", 3000)).toBe("needs improvement");
    expect(rate("cls", 0.3)).toBe("poor");
    expect(rate("inp", 150)).toBe("good");
  });
});
