import { describe, expect, it } from "vitest";
import { releaseCheck } from "../src/kit/contrast";
import { decide, p95, type Bucket } from "../src/lib/experiment";
import { addsProduct } from "../src/lib/member";

const bucket = (count: number, conversions: number, ms: number, errors = 0): Bucket => ({ count, conversions, errors, latencies: Array(count).fill(ms) });

describe("component release check", () => {
  it("blocks an accent that white text cannot be read on", () => {
    expect(releaseCheck("#f687b3").ok).toBe(false);
    expect(releaseCheck("#f56565").ok).toBe(false);
    expect(releaseCheck("#97266d").ok).toBe(true);
    expect(releaseCheck("#553c9a").ok).toBe(true);
  });
});

describe("experiment decision", () => {
  it("holds a lift that slows the page", () => {
    expect(decide(bucket(200, 20, 20), bucket(200, 40, 320)).decision).toBe("hold");
  });
  it("ships a clear, fast lift", () => {
    expect(decide(bucket(200, 20, 20), bucket(200, 45, 30)).decision).toBe("ship");
  });
  it("waits when the lift could be chance or the sample is small", () => {
    expect(decide(bucket(200, 20, 20), bucket(200, 23, 30)).decision).toBe("keep running");
    expect(decide(bucket(20, 1, 20), bucket(20, 9, 30)).decision).toBe("keep running");
  });
  it("holds on errors", () => {
    expect(decide(bucket(200, 20, 20), bucket(200, 45, 30, 10)).decision).toBe("hold");
  });
  it("takes the 95th percentile", () => {
    expect(p95(Array.from({ length: 100 }, (_, i) => i + 1))).toBe(95);
  });
  it("sample members show a lift that is clear of chance", () => {
    const ids = Array.from({ length: 400 }, (_, i) => `m-${String(i + 1).padStart(4, "0")}`);
    const a = ids.filter((id, i) => i % 2 === 0 && addsProduct(id, "A")).length;
    const b = ids.filter((id, i) => i % 2 === 1 && addsProduct(id, "B")).length;
    expect(decide(bucket(200, a, 20), bucket(200, b, 30)).decision).toBe("ship");
  });
});
