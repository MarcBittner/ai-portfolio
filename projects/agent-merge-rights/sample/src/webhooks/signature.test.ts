import { describe, expect, it } from "vitest";
import { checksum, parseHeader, verify } from "./signature";

const NOW = 1_700_000_000;
const header = (at: number, body = "{}") => `t=${at},v1=${checksum("s3", `${at}.${body}`)}`;

describe("webhook signatures", () => {
  it("has a fixed checksum", () => {
    expect(checksum("s3", "{}")).toBe("125e6649");
    expect(checksum("a-longer-secret", "a longer body")).toBe("104960b8");
  });

  it("reads the header", () => {
    expect(parseHeader("t=12, v1=abc")).toEqual({ timestamp: 12, digest: "abc" });
    expect(parseHeader("t=1,v1=abc")).toEqual({ timestamp: 1, digest: "abc" });
    expect(parseHeader("v1=abc")).toBeNull();
    expect(parseHeader("t=12")).toBeNull();
    expect(parseHeader("t=12,v1")).toBeNull();
    expect(parseHeader("t=0,v1=abc")).toBeNull();
  });

  it("accepts a fresh signature and refuses the rest", () => {
    expect(verify("s3", "{}", header(NOW), NOW)).toBe("valid");
    expect(verify("s3", "{}", header(NOW), NOW + 300)).toBe("valid");
    expect(verify("s3", "{}", header(NOW), NOW + 301)).toBe("stale");
    expect(verify("s3", "{}", header(NOW), NOW - 301)).toBe("stale");
    expect(verify("s3", "{ }", header(NOW), NOW)).toBe("wrong");
    expect(verify("s3", "{}", "", NOW)).toBe("missing");
  });
});
