/** From the diagnosis to one change: which setting, what value, and what the usual other fixes would do. */
import type { Report } from "./diagnose";
import { ASK_MS, averageArrived, headOf, matrixDelayMs, replay, roomIn, type Matrix, type Outcome, type Settings } from "./replay";

/** `rttGuessed`: nobody measured the round trip, so what rests on it says so. */
export type Limits = { rttMs: number; maxDelayMs: number; rttGuessed?: boolean };
export type FixId = "bitrate" | "packet" | "resend" | "parity";
export type Verdict = "works" | "late" | "better" | "same" | "worse";
export type Fix = { id: FixId; label: string; settings: Settings; outcome: Outcome; verdict: Verdict; why: string };

/** Share of the measured rate the whole feed may use. */
export const HEADROOM = 0.8;

const n = (x: number) => Math.round(x).toLocaleString("en-US");
export const ms = (x: number) => (x >= 1000 ? `${(x / 1000).toFixed(1)} s` : `${n(x)} ms`);

export function current(r: Report): Settings {
  return { bitrate: 1, packet: r.match.sent.reduce((m, p) => Math.max(m, p.udp.size), 0), protect: r.match.kind === "srt" ? "resend" : "none", latencyMs: r.latencyMs ?? 0 };
}

/**
 * Buffer a resend needs: enough round trips that less than one packet an hour stays lost, plus the longest outage.
 * SRT's own guide starts at four round trips, so the result is never below that.
 */
export function neededLatency(r: Report, rttMs: number): { rounds: number; ms: number; outageMs: number } {
  const outageMs = r.outages.reduce((m, o) => Math.max(m, (o.to - o.from) * 1000), 0);
  const perHour = (r.match.sent.filter((p) => !p.resend).length / r.seconds) * 3600;
  let rounds = 1;
  while (r.scatter > 0 && rounds < 12 && perHour * r.scatter ** (rounds + 1) >= 1) rounds++;
  const need = outageMs + rounds * (rttMs + ASK_MS) + r.jitterMs;
  return { rounds, outageMs, ms: Math.ceil(Math.max(need, 4 * rttMs) / 10) * 10 };
}

/**
 * Rate and burst for a full link. The whole feed, headers included, gets 80% of the measured rate. No single frame may
 * be larger than 60% of the buffer in the link: a key frame leaves the encoder in one lump, and what does not fit is lost.
 */
export function fittingRate(r: Report): { bitrate: number; maxFrame?: number } {
  if (!r.rate) return { bitrate: 0.5 };
  const top = Math.max(0.05, Math.min(1, Math.floor(((HEADROOM * r.rate.kbps) / r.sentKbps) * 100) / 100));
  const mean = r.frames.length ? (r.frames.reduce((n, f) => n + f.bytes, 0) / r.frames.length) * top : 0;
  // With an unknown buffer, a quarter of a second of video is a careful guess.
  const lump = r.rate.bufferSeen ? 0.6 * r.rate.queueBytes : (HEADROOM * r.rate.kbps * 125) / 4;
  const maxFrame = r.frames.length ? Math.round(Math.max(lump, 1.5 * mean)) : undefined;
  for (let bitrate = top; bitrate > top / 2; bitrate -= 0.04)
    if (quality(replay(r, { ...current(r), bitrate, maxFrame }, 0)) >= 0.99) return { bitrate: Math.round(bitrate * 100) / 100, maxFrame };
  return { bitrate: top, maxFrame };
}

/** The most frugal parity block that still fits the delay allowed. */
export function fittingMatrix(r: Report, maxDelayMs: number): Matrix {
  const sizes = [{ columns: 10, rows: 5 }, { columns: 5, rows: 5 }, { columns: 4, rows: 4 }];
  return sizes.find((m) => matrixDelayMs(r, m) <= maxDelayMs) ?? sizes[2];
}

const quality = (o: Outcome) => (o.picture ? o.picture.shown / o.picture.frames : o.lostPct <= 0.1 ? 1 : 0.98 - o.lostPct / 100);

function judge(r: Report, now: Outcome, o: Outcome, limits: Limits): Verdict {
  if (quality(o) >= 0.99) return o.delayMs > limits.maxDelayMs ? "late" : "works";
  if (quality(o) > quality(now) + 0.1) return "better";
  return quality(o) < quality(now) - 0.02 || o.lostPct > now.lostPct + 3 ? "worse" : "same";
}

export function fixes(r: Report, limits: Limits): Fix[] {
  const base = current(r);
  const now = replay(r, base, limits.rttMs);
  const need = neededLatency(r, limits.rttMs);
  const slower = fittingRate(r);
  const smaller = r.size ? r.size.passes : Math.min(1000, base.packet);
  // While size is the open question, show what a switch to SRT does with the payload it ships with.
  const srtHead = headOf(r, "srt");
  const srtPacket = srtHead + (r.size ? 1316 : Math.max(188, Math.min(1316, roomIn(r, r.largestArrived, "srt"))));
  const matrix = fittingMatrix(r, limits.maxDelayMs);
  const extra = Math.round((1 / matrix.columns + 1 / matrix.rows) * 100);
  const list: Omit<Fix, "outcome" | "verdict" | "why">[] = [
    { id: "bitrate", label: slower.maxFrame ? `Bitrate at ${Math.round(slower.bitrate * 100)}%, key frames under ${n(slower.maxFrame / 1000)} kB` : `Lower the bitrate to ${Math.round(slower.bitrate * 100)}%`, settings: { ...base, ...slower } },
    { id: "packet", label: `Send packets of at most ${n(smaller)} bytes`, settings: { ...base, packet: smaller } },
    { id: "resend", label: `Resend lost packets (SRT, ${ms(need.ms)} buffer)`, settings: { ...base, packet: srtPacket, protect: "resend", latencyMs: need.ms } },
    { id: "parity", label: `Add parity packets (FEC ${matrix.columns} × ${matrix.rows}, ${extra}% extra)`, settings: { ...base, protect: "parity", matrix } },
  ];
  return list.map((f) => {
    const outcome = replay(r, f.settings, limits.rttMs);
    const verdict = judge(r, now, outcome, limits);
    return { ...f, outcome, verdict, why: why(r, f.id, f.settings, outcome, verdict, limits) };
  });
}

function why(r: Report, id: FixId, s: Settings, o: Outcome, verdict: Verdict, limits: Limits): string {
  if (r.finding === "before") return "The packets are gone before they reach this link.";
  if (r.finding === "clean" || r.finding === "repaired") return "There is nothing left to fix on this link.";
  if (verdict === "late") return `The picture would be whole, but ${ms(o.delayMs)} behind. You allow ${ms(limits.maxDelayMs)}.`;
  if (r.finding === "size") {
    const top = n(r.size!.passes);
    if (id === "bitrate") return `A smaller frame is still cut into full-size packets, and those are over ${top} bytes.`;
    if (id === "resend") return `SRT's default 1,316-byte payload makes ${n(s.packet)}-byte packets. Each resend dies like the first copy.`;
    if (id === "parity") return "The parity packets are larger still, so they die too.";
    return `All packets fit, if the link can carry ${n(o.loadKbps)} kbit/s. So far it has carried ${n(averageArrived(r))}, so capture again after the change.`;
  }
  if (r.finding === "rate") {
    if (id === "bitrate") return `The feed drops to ${n(o.loadKbps)} kbit/s and leaves ${Math.round((1 - o.loadKbps / r.rate!.kbps) * 100)}% of the link free.${s.maxFrame ? ` ${r.rate!.bufferSeen ? "The smaller key frames fit its buffer." : "Smaller key frames keep the bursts down."}` : ""}`;
    if (id === "packet") return "Smaller packets carry more headers, so the full link gets a little fuller.";
    return `It adds traffic to a link that is already full: ${id === "resend" ? "up to " : ""}${n(o.loadKbps)} kbit/s into ${n(r.rate!.kbps)}.`;
  }
  const outage = r.outages.length ? ` An outage of ${ms(Math.max(...r.outages.map((x) => (x.to - x.from) * 1000)))} still gets through.` : "";
  if (id === "bitrate") return `The link loses ${(r.scatter * 100).toFixed(1)}% of packets however few you send.${outage}`;
  if (id === "packet") return "More packets for the same picture, each with the same chance to be lost.";
  if (id === "resend") return `Each loss is asked for again within the ${ms(s.latencyMs)} buffer${r.outages.length ? ", outages included" : ""}.`;
  return `Single losses are repaired without asking. The wait is ${ms(o.delayMs)}.${outage}`;
}

export type Advice = { fix: Fix | null; headline: string; change: string; leave: string };

export function advise(r: Report, limits: Limits, list = fixes(r, limits)): Advice {
  const get = (id: FixId) => list.find((f) => f.id === id)!;
  const pct = ((100 * r.lost) / r.sent).toFixed(r.lost / r.sent < 0.1 ? 1 : 0);
  if (r.finding === "size")
    return {
      fix: get("packet"), headline: `Packets over ${n(r.size!.passes)} bytes never arrive`,
      change: `Packet size: at most ${n(r.size!.passes)} bytes, IP header included.`,
      leave: "Leave the bitrate and the resend settings alone. They cannot help here.",
    };
  if (r.finding === "rate" && r.rate!.bufferSeen && r.sentKbps < r.rate!.kbps * 0.95)
    return {
      fix: get("bitrate"), headline: `The average rate fits, but bursts overflow the link's ${n(r.rate!.queueBytes / 1000)} kB buffer`,
      change: `Encoder buffer: small enough that no key frame is over ${n((get("bitrate").settings.maxFrame ?? r.rate!.queueBytes / 2) / 1000)} kB.`,
      leave: "Do not add resends or parity. They make the bursts larger.",
    };
  if (r.finding === "rate")
    return {
      fix: get("bitrate"), headline: `The feed needs ${n(r.sentKbps)} kbit/s, the link carries ${n(r.rate!.kbps)}`,
      change: `Bitrate: ${Math.round(get("bitrate").settings.bitrate * 100)}% of today's, so the feed uses about ${HEADROOM * 100}% of the link.`,
      leave: "Do not add resends or parity. They put more traffic on a full link.",
    };
  if (r.finding === "radio") {
    const resend = get("resend");
    const headline = r.outages.length
      ? `The link drops out for ${ms(Math.max(...r.outages.map((o) => (o.to - o.from) * 1000)))} or more and loses ${(r.scatter * 100).toFixed(1)}% in between`
      : `The link loses ${pct}% of packets here and there, whatever their size`;
    if (resend.settings.latencyMs <= limits.maxDelayMs)
      return { fix: resend, headline, change: `Resend lost packets: SRT with a ${ms(resend.settings.latencyMs)} buffer${limits.rttGuessed ? `, if the round trip is ${ms(limits.rttMs)}` : ""}.`, leave: "Leave the bitrate alone. The share that gets lost would stay the same." };
    const parity = get("parity");
    if (parity.verdict === "late" || parity.outcome.delayMs > limits.maxDelayMs)
      return {
        fix: null, headline,
        change: `Nothing repairs this within ${ms(limits.maxDelayMs)}: resending needs ${ms(resend.settings.latencyMs)} and parity ${ms(parity.outcome.delayMs)}.`,
        leave: "Allow more delay, or work on the link itself: antenna, view of the sky, power.",
      };
    return {
      fix: parity, headline,
      change: `Resending needs ${ms(resend.settings.latencyMs)} of delay and you allow ${ms(limits.maxDelayMs)}. Add parity packets instead.`,
      leave: r.outages.length ? "No setting hides the outages within that delay. Look at the antenna, its view of the sky and the power." : "Two losses close together will still show as a short freeze.",
    };
  }
  if (r.finding === "before")
    return {
      fix: null, headline: `${n(r.before)} packets were already gone before the first capture`,
      change: "Look between the camera and the first capture point: cable, switch port, Wi-Fi, encoder load.",
      leave: r.lost ? `The link itself lost ${n(r.lost)} more. Fix the camera side first.` : "Do not touch the tunnel or the radio link. It delivered every packet it was given.",
    };
  if (r.finding === "repaired")
    return {
      fix: null, headline: `The link still loses packets, and all ${n(r.repaired)} were resent in time`,
      change: `Nothing. ${n(r.lost)} copies were lost on the way and none is missing at the far side.`,
      leave: "Keep the resend buffer as it is.",
    };
  if (r.match.notJudged.after > 20)
    return {
      fix: null, headline: `Every packet arrived up to second ${r.seconds.toFixed(1)}, then the far side is silent`,
      change: "Find out which capture stopped first. If the far one was still running, the feed died at that moment: check the tunnel and the route.",
      leave: "If the far capture was simply stopped first, nothing is wrong.",
    };
  return {
    fix: null, headline: "Every packet arrived",
    change: `Nothing. The busiest second carried ${n(r.carriedKbps)} kbit/s, the largest packet was ${n(r.largestArrived)} bytes.`,
    leave: "Above that rate or size this capture proves nothing.",
  };
}
