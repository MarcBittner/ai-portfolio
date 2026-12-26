/** The recordings: the app's findings against the lab link's own drop log, and its predictions against the next recording. */
import { readFileSync } from "node:fs";
import { describe, expect, test } from "vitest";
import { compare } from ".";
import { advise, fixes } from "./advice";
import type { Report } from "./diagnose";
import { sheet, sheetText } from "./sheet";
import { INCIDENTS } from "../samples";

type Truth = { link: Record<string, number>; log: [number, number, string | null][] };
const load = (name: string) => {
  const file = (side: string) => readFileSync(new URL(`../../public/samples/${name}-${side}.pcap`, import.meta.url));
  const truth: Truth = JSON.parse(readFileSync(new URL(`../../../lab/truth/${name}.json`, import.meta.url), "utf8"));
  return { report: compare(file("camera"), file("post")).report, truth };
};
const limits = (id: string) => INCIDENTS.find((i) => i.id === id)!.limits;
const NAMES: Record<string, string> = { size: "size", queue: "rate", outage: "outage", loss: "scatter" };

/** The log is in sending order, and so is the capture. */
function agreement(r: Report, truth: Truth) {
  const video = new Set(r.match.sent.map((p) => (r.match.kind === "rtp" ? p.seq! & 65535 : p.seq!)));
  const log = truth.log.filter(([q, size]) => video.has(q) && size > 100);
  const seen = r.match.sent.map((p, k) => ({ q: r.match.kind === "rtp" ? p.seq! & 65535 : p.seq!, size: p.udp.size, cause: r.cause[k] })).filter((p) => p.size > 100);
  const from = log.findIndex(([q]) => q === seen[0].q);
  const same = seen.filter((p, k) => {
    const entry = log[from + k];
    expect(entry[0]).toBe(p.q);
    return (entry[2] ? NAMES[entry[2]] : null) === p.cause;
  }).length;
  return { same, of: seen.length };
}

describe.each(["tunnel-1", "tunnel-2", "tunnel-3", "fade-1", "fade-2", "switch-1"])("%s", (name) => {
  test("names the cause of each packet as the link logged it", () => {
    const { report, truth } = load(name);
    const { same, of } = agreement(report, truth);
    expect(of).toBeGreaterThan(800);
    expect(same / of).toBeGreaterThan(0.997);
  });
});

test("recovers the settings of the lab link", () => {
  expect(load("tunnel-1").report.size!.passes).toBe(load("tunnel-1").truth.link.inner_max);
  const { rate } = load("tunnel-2").report;
  const { link } = load("tunnel-2").truth;
  expect(Math.abs(rate!.kbps / link.rate - 1)).toBeLessThan(0.01);
  expect(Math.abs(rate!.queueBytes / link.queue - 1)).toBeLessThan(0.05);
});

test("each next recording used the values of the change sheet before it", () => {
  const text = (name: string, id: string) => sheetText(sheet(load(name).report, limits(id)));
  const { link: second } = load("tunnel-2").truth;
  expect(text("tunnel-1", "tunnel")).toContain(`pkt_size=${second.pkt}`);
  const { link: third } = load("tunnel-3").truth;
  expect(text("tunnel-2", "tunnel")).toContain(`-b:v ${third.bitrate}k -maxrate ${third.bitrate}k -bufsize ${third.bufsize}k`);
  const { link: srt } = load("fade-2").truth;
  expect(text("fade-1", "fade")).toContain(`pkt_size=${srt.pkt}&latency=${srt.latency * 1000}`);
});

test("the predicted load after each fix is within 5% of what was then recorded", () => {
  const predicted = (name: string) => advise(load(name).report, limits("tunnel")).fix!.outcome;
  expect(Math.abs(predicted("tunnel-1").loadKbps / load("tunnel-2").report.sentKbps - 1)).toBeLessThan(0.05);
  expect(Math.abs(predicted("tunnel-2").loadKbps / load("tunnel-3").report.sentKbps - 1)).toBeLessThan(0.05);
  expect(predicted("tunnel-2").picture!.shown).toBe(load("tunnel-3").report.picture!.shown);
});

test("only one of the four usual fixes works in each sample with a fault on the link", () => {
  const works = (name: string, id: string) => fixes(load(name).report, limits(id)).filter((f) => f.verdict === "works").map((f) => f.id);
  expect(works("tunnel-1", "tunnel")).toEqual(["packet"]);
  expect(works("tunnel-2", "tunnel")).toEqual(["bitrate"]);
  expect(works("fade-1", "fade")).toEqual(["resend"]);
  expect(works("switch-1", "switch")).toEqual([]);
});

test("less delay allowed changes the advice, and too little leaves none", () => {
  const { report } = load("fade-1");
  const ask = (maxDelayMs: number) => advise(report, { rttMs: 603, maxDelayMs });
  expect(ask(3000).fix?.id).toBe("resend");
  expect(ask(1000).fix?.id).toBe("parity");
  expect(ask(200).fix).toBeNull();
});

test("the capture after the bitrate change meets the target on the change sheet", () => {
  const text = sheetText(sheet(load("tunnel-2").report, limits("tunnel")));
  const target = Number(/average at most (\d+) kbit/.exec(text)?.[1]);
  const { sentKbps, lost } = load("tunnel-3").report;
  expect(sentKbps).toBeLessThanOrEqual(target);
  expect(target).toBeLessThan(0.9 * load("tunnel-2").report.rate!.kbps);
  expect(lost).toBe(0);
});

test("the capture commands also record the routers' ICMP messages", () => {
  expect(sheetText(sheet(load("tunnel-1").report, limits("tunnel")))).toContain("'(udp and host 172.20.8.40) or icmp or icmp6'");
});
