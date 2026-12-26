import { diagnose, type Report } from "./diagnose";
import { pairStreams } from "./match";
import { readCapture } from "./pcap";

export type Compared = { feeds: string[]; report: Report };

export function compare(near: ArrayBuffer | Uint8Array, far: ArrayBuffer | Uint8Array, feed = 0): Compared {
  const a = readCapture(near);
  const b = readCapture(far);
  const pairs = pairStreams(a, b);
  const pick = Math.min(feed, pairs.length - 1);
  const feeds = pairs.map(({ near: s }) => `${s.kind.toUpperCase()} ${s.codec === "unknown" ? "" : s.codec + " "}to ${s.to}`);
  return { feeds, report: diagnose(a, b, pairs[pick]) };
}
