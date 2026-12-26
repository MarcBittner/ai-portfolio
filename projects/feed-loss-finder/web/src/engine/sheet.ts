/** The change sheet: what to set, how to prove it, how to go back, what to tell the operator. */
import { advise, fittingRate, ms, type Fix, type Limits } from "./advice";
import type { Report } from "./diagnose";
import { headOf, roomIn } from "./replay";

export type Section = { title: string; lines: { text: string; code?: boolean }[] };

const say = (text: string) => ({ text });
const code = (text: string) => ({ text, code: true });

/** The sender's address with the packet size that makes IP packets of at most `packet` bytes. */
function address(r: Report, packet: number): string {
  const { kind, to, codec } = r.match.stream;
  const ip = r.ipHead + 8;
  if (kind === "srt") return `srt://${to}?pkt_size=${roomIn(r, packet, "srt")}`;
  if (kind === "ts") return `udp://${to}?pkt_size=${roomIn(r, packet, "ts")}`;
  if (kind === "rtp" && codec === "MPEG-TS") return `rtp://${to}?pkt_size=${12 + roomIn(r, packet - 12, "ts")}`;
  return `${kind}://${to}?pkt_size=${packet - ip}`;
}

/** Video bitrate to set, in kbit/s, rounded down to 10. */
export function videoKbps(r: Report, share: number): number {
  const media = r.frames.length
    ? r.frames.reduce((n, f) => n + f.bytes, 0)
    : r.match.sent.reduce((n, p) => n + p.udp.payloadLen, 0);
  return Math.max(10, Math.floor((((media * 8) / 1000 / r.seconds) * share) / 10) * 10);
}

export function sheet(r: Report, limits: Limits, list?: Fix[]): Section[] {
  const advice = advise(r, limits, list);
  const { to } = r.match.stream;
  const port = to.slice(to.lastIndexOf(":") + 1);
  const host = to.slice(0, -port.length - 1).replace(/[[\]]/g, "");
  const ip = r.ipHead + 8;
  const capture = (side: string) => code(`tcpdump -i <LAN interface> -s ${r.match.stream.codec === "MPEG-TS" ? 0 : 128} -w ${side}.pcap '(udp and host ${side === "camera-side" ? host : "<post>"}) or icmp or icmp6'`);
  const out: Section[] = [{ title: "Finding", lines: [say(advice.headline + "."), say(advice.change), say(advice.leave)] }];
  const change: Section = { title: "Change", lines: [] };
  const back: Section = { title: "Go back", lines: [] };
  const prove: Section = { title: "Prove it", lines: [] };
  let operator = "";
  const old = say("Point the encoder at the old address again:");
  const largest = r.match.sent.reduce((m, p) => Math.max(m, p.udp.size), 0);
  const far = host.includes(":") ? `[${host}]` : host;

  if (r.finding === "size") {
    const top = r.size!.passes;
    change.lines.push(
      say("On the camera or encoder, set the RTP or UDP packet size (some menus call it MTU). ffmpeg:"), code(address(r, top)),
      say("Or on the tunnel interface, so that senders which listen to path MTU learn it too:"), code(`ip link set dev <tunnel> mtu ${top}`));
    if (r.match.kind !== "srt" && roomIn(r, top, "srt") >= 188) change.lines.push(say("If you move to SRT later, its default payload is too big for this path. Use:"), code(`pkt_size=${roomIn(r, top, "srt")}`));
    back.lines.push(code(address(r, largest)), code("ip link set dev <tunnel> mtu <old value, note it first>"));
    prove.lines.push(
      say("From the camera's network, with fragmenting forbidden. The first must answer, the second must not:"),
      code(`ping -M do -s ${top - ip} ${host}`), code(`ping -M do -s ${r.size!.fails - ip} ${host}`));
    operator = "We are making the video packets smaller so they fit the tunnel. The picture will drop once for a few seconds.";
  } else if (r.finding === "rate") {
    const { bitrate, maxFrame } = fittingRate(r);
    const v = videoKbps(r, bitrate);
    const buffer = Math.floor(Math.min(v / 2, maxFrame ? (maxFrame * 8) / 1000 : Infinity));
    change.lines.push(
      say("On the encoder, cap the video. ffmpeg:"),
      code(`-b:v ${v}k -maxrate ${v}k -bufsize ${buffer}k`),
      say(r.rate!.bufferSeen
        ? `The link buffers about ${Math.round(r.rate!.queueBytes / 1000)} kB. A key frame larger than that loses its end, so bufsize matters as much as the bitrate.`
        : "The link was full all the time, so the size of its buffer cannot be read from this capture. The bufsize above is a careful guess."),
      say("If the picture gets too soft at that rate, lower the resolution or frame rate, not the cap."));
    back.lines.push(say("Set the encoder back to its old bitrate and buffer. Note both before you start."));
    prove.lines.push(say(`The feed must average at most ${Math.round(0.85 * r.rate!.kbps)} kbit/s and lose no packet for five minutes, moving scene included.`));
    operator = "We are lowering the video rate to what the link can carry. Fine detail gets softer, but the picture stops freezing.";
  } else if (r.finding === "radio" && advice.fix?.id === "resend") {
    const s = advice.fix.settings;
    if (r.match.kind === "srt") {
      change.lines.push(say(`Raise the SRT latency on both ends${r.latencyMs ? `, now ${ms(r.latencyMs)}` : ""}. ffmpeg counts it in microseconds:`), code(`latency=${s.latencyMs * 1000}`));
      back.lines.push(say("Set the old latency on both ends again."));
    } else change.lines.push(
      say("Carry the feed as MPEG-TS over SRT. Both ends need the same latency. ffmpeg counts it in microseconds:"),
      code(`-f mpegts "srt://${far}:7001?pkt_size=${roomIn(r, s.packet, "srt")}&latency=${s.latencyMs * 1000}"`), code(`srt://0.0.0.0:7001?mode=listener&latency=${s.latencyMs * 1000}`),
      say("Allow UDP 7001 in both directions. SRT needs the way back for its resend requests."));
    if (r.match.kind !== "srt") back.lines.push(old, code(address(r, largest)));
    prove.lines.push(say("Loss on the link will stay. What counts is that no packet is missing after the resends."));
    operator = `The picture will be ${ms(s.latencyMs)} behind real time. Do not steer anything by it.`;
  } else if (r.finding === "radio" && advice.fix) {
    const { columns, rows } = advice.fix.settings.matrix!;
    change.lines.push(
      say("Add parity (SMPTE 2022-1) on both ends. It needs MPEG-TS in RTP and two more UDP ports. ffmpeg can send it but not repair with it, so the receiver has to be a decoder that can:"),
      code(`-f rtp_mpegts -fec prompeg=l=${columns}:d=${rows} rtp://${to}`),
      say(`Open UDP ${Number(port) + 2} and ${Number(port) + 4} too.`));
    back.lines.push(old, code(address(r, largest)));
    prove.lines.push(say("Single losses must be repaired. Outages will still show."));
    operator = "Short freezes will still happen when the link drops out. Report the time and which way the antenna faced.";
  } else if (r.finding === "radio") {
    change.lines.push(say("No setting on the video side. Look at the terminal: antenna position, view of the sky, connectors, power."));
    prove.lines.push(say("Loss and outages must both go down in the next pair of captures."));
    operator = "The link itself drops out. Keep the antenna still and its view of the sky free, and note the time of each freeze.";
  } else if (r.finding === "before") {
    change.lines.push(
      say("Read the error counters on the camera's switch port and on the capture machine:"), code("ip -s link show <interface>"), code("ethtool -S <interface> | grep -iE 'err|drop|crc'"),
      say("Swap the cable, move the camera to another port, and take Wi-Fi out of the path if it is there."));
    back.lines.push(say("Nothing on the link was changed."));
    prove.lines.push(say("Capture on the camera side again. Its own packet numbers must run without a gap."));
    operator = "The fault is on your side of the tunnel, near the camera. Check the camera's cable and port first.";
  } else {
    change.lines.push(say("No change. Write down the settings of both ends as they are now."));
    prove.lines.push(say("Keep both capture files as the record of a working feed."));
    operator = r.finding === "repaired" ? `The feed is good. The picture is ${ms(r.latencyMs ?? 0)} behind real time by design.` : "The feed is good. If it freezes, note the time before you restart anything.";
  }
  if (r.finding !== "clean" && r.finding !== "repaired") prove.lines.push(say("Then take both captures again and compare them here:"), capture("camera-side"), capture("far-side"));
  return [...out, change, prove, ...(back.lines.length ? [back] : []), { title: "Tell the operator", lines: [say(operator)] }];
}

export const sheetText = (sections: Section[]) =>
  sections.map((s) => `${s.title.toUpperCase()}\n${s.lines.map((l) => (l.code ? `    ${l.text}` : l.text)).join("\n")}`).join("\n\n") + "\n";
