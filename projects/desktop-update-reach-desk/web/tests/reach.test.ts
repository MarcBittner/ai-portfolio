import { describe, expect, it } from "vitest";
import { correctFeed, withFeed } from "../src/core/feed.ts";
import { judge } from "../src/core/judge.ts";
import { readRelease } from "../src/core/release.ts";
import { checkForUpdate, signatureStatus } from "../src/core/updater.ts";
import { DAY, group, installed, sample, sampleFiles } from "./helpers.ts";

const kinds = (j: ReturnType<typeof judge>) => j.groups.map((g) => [g.group.users, g.outcome.kind]);

describe("installer signed after the feed was written", () => {
  it("stops every Windows copy, and proves the cause from the bytes", async () => {
    const j = judge((await sample("signed-by-hand")).win!, installed, DAY);
    expect(kinds(j)).toEqual([[412, "refuses"], [96, "refuses"], [31, "refuses"]]);
    expect(j.arrive).toBe(0);
    expect(j.total).toBe(539);
    expect(j.go).toBe(false);
    expect(j.groups[0]!.outcome.log).toMatch(/^sha512 checksum mismatch, expected UAfG/);
    expect(j.checks.find((c) => c.id === "feed")!.detail).toMatch(/signature removed.*exactly the hash in latest\.yml/s);
  });

  it("a different installer under the same name is not blamed on signing", async () => {
    const files = sampleFiles("signed-by-hand").map((f) =>
      f.name.endsWith(".exe") ? { ...f, bytes: sampleFiles("rebuilt").find((o) => o.name === f.name)!.bytes } : f);
    const check = judge((await readRelease(files)).win!, installed, DAY).checks.find((c) => c.id === "feed")!;
    expect(check.status).toBe("block");
    expect(check.detail).toMatch(/not only a signature/);
  });

  it("the corrected feed uncovers the second fault: 508 copies pinned to the old name", async () => {
    const win = (await sample("signed-by-hand")).win!;
    const fixed = withFeed(win, correctFeed(win).text);
    const j = judge(fixed, installed, DAY);
    expect(kinds(j)).toEqual([[412, "locked"], [96, "locked"], [31, "updates"]]);
    expect(j.arrive).toBe(31);
    expect(j.go).toBe(false);
    expect(j.groups[0]!.outcome.log).toMatch(/^New version 1\.9\.0 is not signed by the application owner/);
  });
});

describe("macOS side of the same release", () => {
  it("goes out to 723 copies and leaves 17 on macOS 11 where they are", async () => {
    const j = judge((await sample("signed-by-hand")).mac!, installed, DAY);
    expect(kinds(j)).toEqual([[538, "updates"], [121, "updates"], [64, "updates"], [17, "held"]]);
    expect(j.arrive).toBe(723);
    expect(j.go).toBe(true);
  });
});

describe("macOS feed written by one of two runners", () => {
  it("Intel copies find no file, and one corrected feed repairs both faults", async () => {
    const mac = (await sample("two-mac-runners")).mac!;
    const before = judge(mac, installed, DAY);
    expect(kinds(before)).toEqual([[538, "updates"], [121, "refuses"], [64, "updates"], [17, "refuses"]]);
    const fix = correctFeed(mac);
    expect(fix.text).toMatch(/minimumSystemVersion: 21\.0\.0/);
    const after = judge(withFeed(mac, fix.text), installed, DAY);
    expect(kinds(after)).toEqual([[538, "updates"], [121, "updates"], [64, "updates"], [17, "held"]]);
    expect(after.go).toBe(true);
  });

  it("without the minimum version, macOS 11 would install an app that cannot open", async () => {
    const mac = (await sample("signed-by-hand")).mac!;
    const j = judge(withFeed(mac, mac.feedText!.replace(/minimumSystemVersion.*\n/, "")), installed, DAY);
    expect(kinds(j).at(-1)).toEqual([17, "breaks"]);
    expect(j.go).toBe(false);
  });

  it("a macOS number instead of a Darwin number protects nobody", async () => {
    const mac = (await sample("signed-by-hand")).mac!;
    for (const value of ["12.0.0", "12.0"]) {
      const j = judge(withFeed(mac, mac.feedText!.replace("21.0.0", value)), installed, DAY);
      expect(kinds(j).at(-1)).toEqual([17, "breaks"]);
    }
  });

  it("a Mac signed by another team is locked out", async () => {
    const mac = (await sample("signed-by-hand")).mac!;
    const other = group({ platform: "mac", arch: "arm64", os: "15.3", trusts: ["AAAAAAAAAA"] });
    expect(checkForUpdate(mac, other, DAY).kind).toBe("locked");
  });
});

describe("signature", () => {
  it("one changed byte after signing breaks it", async () => {
    const files = sampleFiles("rebuilt");
    const exe = files.find((f) => f.name.endsWith(".exe"))!;
    exe.bytes[5000]! ^= 1;
    const win = (await readRelease(files)).win!;
    expect(win.files.find((f) => f.win)!.win!.signature.state).toBe("altered");
    const j = judge(withFeed(win, correctFeed(win).text), [group({ trusts: ["Cuebird Inc"] })], DAY);
    expect(j.groups[0]!.outcome.kind).toBe("refuses");
  });

  it("without a timestamp it dies with the certificate, with one it does not", async () => {
    const signature = (await sample("bridge")).win!.files.find((f) => f.win)!.win!.signature;
    expect(signature.subject.CN).toBe("Cuebird Software Ltd");
    expect(signature.timestamp!.toISOString()).toBe("2026-03-16T10:05:00.000Z");
    expect(signatureStatus(signature, "2026-05-01")).toBe("Valid");
    expect(signatureStatus({ ...signature, timestamp: null }, "2026-04-30")).toBe("Valid");
    expect(signatureStatus({ ...signature, timestamp: null }, "2026-05-01")).toBe("NotTimeValid");
  });
});

describe("the update after this one", () => {
  it("a build that does not name its own signer is held, even when all copies take it", async () => {
    const win = (await sample("two-mac-runners")).win!;
    expect(judge(win, installed, DAY).go).toBe(true);
    const j = judge({ ...win, appUpdate: { ...win.appUpdate!, publishers: ["Somebody Else"] } }, installed, DAY);
    expect(j.arrive).toBe(539);
    expect(j.go).toBe(false);
    expect(j.checks.find((c) => c.id === "after")!.status).toBe("block");
  });
});

describe("other feed states", () => {
  it("a staged feed offers its share, the rest wait", async () => {
    const win = (await sample("two-mac-runners")).win!;
    const j = judge(withFeed(win, `${win.feedText}stagingPercentage: 10\n`), [group({ users: 412 })], DAY);
    expect(j.arrive).toBe(41);
    expect(j.go).toBe(true);
  });

  it("does not offer the same or an older version", async () => {
    const win = (await sample("two-mac-runners")).win!;
    expect(checkForUpdate(win, group({ version: "1.8.6" }), DAY).kind).toBe("current");
    expect(checkForUpdate(win, group({ version: "1.9.0" }), DAY).kind).toBe("current");
  });

  it("names broken text, a missing file and a missing hash", async () => {
    const win = (await sample("two-mac-runners")).win!;
    const log = (text: string) => checkForUpdate(withFeed(win, text), group(), DAY);
    expect(log("version: [1.8").log).toMatch(/Cannot parse update info/);
    expect(log("").kind).toBe("refuses");
    expect(log("just words").kind).toBe("refuses");
    expect(log("version: 1.9\nfiles: 7").kind).toBe("refuses");
    expect(log(win.feedText!.replaceAll("Cuebird-Setup-1.8.6", "gone")).log).toMatch(/404/);
    expect(log("version: 1.8.6\nfiles:\n  - url: Cuebird-Setup-1.8.6.exe\n").log).toMatch(/checksum/);
  });

  it("says a platform is missing rather than fine", async () => {
    const release = await readRelease(sampleFiles("bridge"));
    expect(release.mac).toBeNull();
    const noFeed = await readRelease(sampleFiles("bridge").filter((f) => f.name !== "latest.yml"));
    expect(judge(noFeed.win!, installed, DAY).go).toBe(false);
    await expect(readRelease([{ name: "notes.txt", bytes: new Uint8Array(3) }])).rejects.toThrow(/no release/i);
  });

  it("reads a truncated or fake installer without falling over", async () => {
    for (const bytes of [new Uint8Array(0), new Uint8Array([0x4d, 0x5a, 1, 2]), sampleFiles("rebuilt")[0]!.bytes.slice(0, 101000)]) {
      const files = sampleFiles("rebuilt").map((f) => (f.name.endsWith(".exe") ? { ...f, bytes } : f));
      expect(judge((await readRelease(files)).win!, installed, DAY).go).toBe(false);
    }
  });
});
