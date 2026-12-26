import { expect, test } from "vitest";
import { compare } from ".";
import { advise, neededLatency } from "./advice";
import { findOutages, findRateLimit, findSizeLimit } from "./diagnose";
import { capture, cell, ether, fragments, ipPacket, pcapOf, rtp, seeded, srt, type Shape } from "./packets.testkit";
import { watch } from "./picture";

const KEY = [0x7c, 0x85];
const DELTA = [0x7c, 0x81];
const LIMITS = { rttMs: 100, maxDelayMs: 3000 };

/** 25 frames a second, a key frame every 10; each frame is three packets of 1,400 bytes and a tail of 500 + 10 * (frame % 10). */
function feed(frames: number, from = 0): Shape[] {
  return Array.from({ length: frames * 4 }, (_, i) => {
    const f = Math.floor(i / 4);
    return rtp({
      t: 100 + f * 0.04 + (i % 4) * 0.0002, seq: from + i, stamp: 3000 * f, size: i % 4 === 3 ? 500 + 10 * (f % 10) : 1400,
      head: f % 10 ? DELTA : KEY, marker: i % 4 === 3,
    });
  });
}
const NAT = { src: "10.77.0.1", sport: 61000 };
const far = (list: Shape[], lost: (i: number) => boolean) => capture(list.filter((_, i) => !lost(i)), -2.35, NAT);

test("packets over a size: all full packets die, the 590-byte tails pass", () => {
  const list = feed(50);
  const { report: r } = compare(capture(list), far(list, (i) => i % 4 !== 3));
  // By hand: 50 frames of 3 full packets. The first captured arrival is the tail of frame 0, so its 3 are out of sight
  // and that frame is not judged.
  expect(r.finding).toBe("size");
  expect(r.size).toMatchObject({ passes: 590, fails: 1400, count: 147 });
  expect(r.causes).toEqual({ size: 147, rate: 0, outage: 0, scatter: 0 });
  expect(r.match.notJudged).toEqual({ before: 3, after: 0 });
  expect(r.picture).toMatchObject({ frames: 49, keys: 4, keysWhole: 0, shown: 0 });
  expect(advise(r, LIMITS).fix?.id).toBe("packet");
});

test("four large losses are too few to blame the size", () => {
  const p = (size: number, arrived: boolean) => ({ arrival: arrived ? 1 : null, partial: false, udp: { size } }) as never;
  const small = Array.from({ length: 100 }, () => p(900, true));
  expect(findSizeLimit([...small, ...Array.from({ length: 4 }, () => p(1400, false))], null)).toBeNull();
  expect(findSizeLimit([...small, ...Array.from({ length: 5 }, () => p(1400, false))], null)).toMatchObject({ passes: 900, count: 5 });
});

test("a firewall that drops later fragments is a size fault, not random loss", () => {
  const list = feed(30);
  const wire = (arrives: boolean) => pcapOf(list.flatMap((p, i) =>
    p.bytes.length < 1000 ? [{ t: p.t, data: ether(fragments(p, 1400, i)[0]) }]
      : fragments(p, 800, i).slice(0, arrives ? 1 : 2).map((data) => ({ t: p.t, data: ether(data) }))));
  const { report: r } = compare(wire(false), wire(true));
  expect(r.finding).toBe("size");
  expect(r.size!.firstFragments).toBeGreaterThan(80);
});

test("sequence numbers wrap, addresses and clocks differ, and nothing is counted twice", () => {
  const list = feed(50, 65500);
  const { report: r } = compare(capture(list), far(list, (i) => i === 60 || i === 61));
  expect([r.sent, r.lost, r.before]).toEqual([200, 2, 0]);
  expect(r.match.clockMs).toBeCloseTo(-2350, 0);
  // Frame 15 breaks; the picture stays gone until the key frame at 20.
  expect(r.picture).toEqual({ frames: 50, whole: 49, keys: 5, keysWhole: 5, shown: 45 });
});

test("gaps in the camera-side capture itself are not blamed on the link", () => {
  const list = feed(50).filter((_, i) => i % 40 !== 7);
  const { report: r } = compare(capture(list), far(list, () => false));
  expect([r.finding, r.before, r.lost]).toEqual(["before", 5, 0]);
  expect(advise(r, LIMITS)).toMatchObject({ fix: null, headline: "5 packets were already gone before the first capture" });
});

test("a packet the first capture skipped but the second has is no loss", () => {
  const list = feed(50);
  const { report: r } = compare(capture(list.filter((_, i) => i !== 50)), capture(list, 1));
  expect([r.finding, r.lost, r.before, r.match.skipped]).toEqual(["clean", 0, 0, 1]);
});

test("swapped files are called out", () => {
  const list = feed(50);
  expect(() => compare(far(list, (i) => i % 4 === 1), capture(list))).toThrow("probably swapped");
});

test("the end of a capture is not counted as loss", () => {
  const list = feed(50);
  const { report: r } = compare(capture(list), far(list, (i) => i >= 150));
  expect([r.lost, r.match.notJudged.after]).toEqual([0, 50]);
  expect(r.notes[0]).toContain("50 packets were sent after");
});

test("an outage and scattered loss are told apart", () => {
  const list = feed(100);
  const { report: r } = compare(capture(list), far(list, (i) => (i >= 200 && i < 240) || i === 20 || i === 333));
  expect(r.causes).toEqual({ size: 0, rate: 0, outage: 40, scatter: 2 });
  expect(r.outages).toHaveLength(1);
  expect(r.outages[0].to - r.outages[0].from).toBeCloseTo(0.3606, 3);
});

test("the buffer for resends, worked out by hand", () => {
  // 240,000 packets an hour at 2 % loss. Still missing after 1, 2, 3 resends: 96, 1.9 and 0.04. So three round trips.
  const sent = Array.from({ length: 1000 }, () => ({ resend: false }));
  const r = { outages: [{ from: 1, to: 1.4 }], scatter: 0.02, jitterMs: 0, seconds: 15, match: { sent } } as never;
  expect(neededLatency(r, 600)).toEqual({ rounds: 3, outageMs: expect.closeTo(400), ms: 2400 });
  // At 100 ms round trip the outage counts for more: 400 + 3 * 110 = 730, above four round trips.
  expect(neededLatency(r, 100).ms).toBe(730);
});

test("the strict decoder, worked out by hand", () => {
  const frames = [true, false, false, true, false, false].map((key) => ({ key }));
  expect(watch(frames, (k) => k !== 1)).toEqual({ frames: 6, whole: 5, keys: 2, keysWhole: 2, shown: 4 });
  expect(watch(frames, (k) => k !== 0)).toEqual({ frames: 6, whole: 5, keys: 2, keysWhole: 1, shown: 3 });
});

/** A bottleneck written on its own, not shared with the code under test. */
function bottleneck(kbps: number, bytes: number, seed: number, offered: number) {
  const random = seeded(seed);
  const out: { t: number; size: number; lost: boolean }[] = [];
  let free = 0;
  for (let t = 0, i = 0; t < 12; i++) {
    const size = 300 + Math.floor(random() * 1000);
    t += (size * 8) / 1000 / offered / 1 * (0.5 + random());
    const waiting = Math.max(0, free - t);
    const lost = (waiting * kbps * 1000) / 8 + size > bytes;
    if (!lost) free = Math.max(free, t) + (size * 8) / 1000 / kbps;
    out.push({ t, size, lost });
  }
  return out;
}

test("recovers rate and buffer of a bottleneck from what it dropped", () => {
  for (const [kbps, bytes, offered] of [[1000, 40000, 1400], [256, 12000, 300], [2000, 100000, 2600], [800, 3500, 900]]) {
    const hit = findRateLimit(bottleneck(kbps, bytes, 3, offered))!;
    expect(hit.fit).toBeGreaterThan(0.85);
    expect(Math.abs(hit.kbps / kbps - 1)).toBeLessThan(0.05);
    expect(Math.abs(hit.queueBytes / bytes - 1)).toBeLessThan(0.2);
    expect(hit.bufferSeen).toBe(true);
  }
});

test("a link that is full from the first packet to the last shows its rate but not its buffer", () => {
  const hit = findRateLimit(bottleneck(1000, 40000, 5, 1600).slice(1200))!;
  expect(Math.abs(hit.kbps / 1000 - 1)).toBeLessThan(0.05);
  expect(hit.bufferSeen).toBe(false);
});

test("random loss is not mistaken for a full link, a size limit or an outage", () => {
  let wrong = 0;
  for (let seed = 1; seed <= 200; seed++) {
    const random = seeded(seed);
    const share = 0.01 + (seed % 10) / 50;
    const sent = bottleneck(1e6, 1e9, seed, 500).slice(0, 800).map((p) => ({ ...p, lost: random() < share }));
    const asSent = sent.map((p) => ({ arrival: p.lost ? null : 1, partial: false, udp: { size: p.size } })) as never;
    if (findRateLimit(sent) || findSizeLimit(asSent, null) || findOutages(sent).length) wrong++;
  }
  expect(wrong).toBeLessThanOrEqual(2);
});

test("SRT: a resend that comes in time repairs the loss, one that never comes does not", () => {
  const list: Shape[] = Array.from({ length: 100 }, (_, i) => srt({ t: 10 + i * 0.01, seq: 5000 + i }));
  const again = srt({ t: 10.5, seq: 5020, resend: true });
  const near = capture([...list, again].sort((a, b) => a.t - b.t));
  const ok = compare(near, capture([...list.filter((_, i) => i !== 20), again], 0.3)).report;
  expect([ok.finding, ok.lost, ok.repaired, ok.missing]).toEqual(["repaired", 1, 1, 0]);
  const bad = compare(near, capture([...list.filter((_, i) => i !== 20 && i !== 40), again], 0.3)).report;
  expect([bad.finding, bad.lost, bad.repaired, bad.missing]).toEqual(["radio", 2, 1, 1]);
});

test("MPEG-TS over UDP is matched by content and its frames are read", () => {
  let cc = 0;
  const list: Shape[] = Array.from({ length: 60 }, (_, i) => ({
    t: 5 + i * 0.02, dport: 1234, bytes: [cell({ pid: 256, cc: cc++, start: i % 3 === 0, key: i % 15 === 0 }), cell({ pid: 256, cc: cc++ })].flat(),
  }));
  const whole = compare(capture(list), capture(list, 7)).report;
  expect([whole.match.kind, whole.sent, whole.lost, whole.before]).toEqual(["ts", 60, 0, 0]);
  expect(whole.picture).toMatchObject({ frames: 20, keys: 4, shown: 20 });
  const holed = list.filter((_, i) => i !== 31);
  expect(compare(capture(holed), capture(holed, 7)).report).toMatchObject({ finding: "before", before: 1 });
});

test("says what is wrong when the captures do not fit together", () => {
  const list = feed(20);
  const other = capture(list.map((p) => ({ ...p, bytes: p.bytes.map((b, i) => (i > 7 && i < 12 ? 9 : b)) })));
  expect(() => compare(capture(list), other)).toThrow("No packet of the feed is in both captures");
  const sealed: Shape[] = Array.from({ length: 40 }, (_, i) => ({ t: i, dport: 51820, bytes: [4, 0, 0, 0, ...Array(28).fill(i)] }));
  expect(() => compare(capture(list), capture(sealed))).toThrow("WireGuard");
  expect(() => compare(capture(list.slice(0, 5)), capture(list))).toThrow("No feed in the camera-side capture");
});

test("silence about ICMP counts only when the capture could have shown it", () => {
  const list = feed(50);
  const arrives = far(list, (i) => i % 4 !== 3);
  expect(compare(capture(list), arrives).report.size).toMatchObject({ named: null, icmpSeen: false });
  // An echo request: ICMP was recorded, and no router message came with it.
  const echo = ether([...ipPacket(list[0]).slice(0, 9), 1, ...ipPacket(list[0]).slice(10, 20), 8, 0, 0, 0, 0, 1, 0, 1]);
  const withPing = pcapOf([{ t: 99, data: echo }, ...list.map((p) => ({ t: p.t, data: ether(ipPacket(p)) }))]);
  expect(compare(withPing, arrives).report.size).toMatchObject({ named: null, icmpSeen: true });
});

test("a round trip nobody measured is named as a guess next to the buffer it leads to", () => {
  const list = feed(100);
  const { report } = compare(capture(list), far(list, (i) => i % 37 === 5));
  expect(advise(report, { ...LIMITS, rttGuessed: true }).change).toContain("if the round trip is 100 ms");
  expect(advise(report, LIMITS).change).not.toContain("if the round trip");
});

test("a feed that goes quiet before the end is not called whole", () => {
  const list = feed(50);
  const { report } = compare(capture(list), far(list, (i) => i >= 150));
  // Packet 149 is in frame 37: 37 * 0.04 s = 1.5 s after the start.
  expect(advise(report, LIMITS).headline).toBe("Every packet arrived up to second 1.5, then the far side is silent");
});
