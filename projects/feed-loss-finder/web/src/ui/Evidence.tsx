import { ms } from "../engine/advice";
import type { Cause, Report } from "../engine/diagnose";
import { CopyButton } from "./Sheet";

const n = (x: number) => Math.round(x).toLocaleString("en-US");
const NAMES: Record<Cause, string> = { size: "too big", rate: "link full", outage: "outage", scatter: "scattered" };

export function Evidence({ r }: { r: Report }) {
  const own = r.match.kind === "udp" || (r.match.kind === "ts" && r.match.sent.some((p) => p.udp.data.length < p.udp.payloadLen));
  const longest = r.outages.reduce((m, o) => Math.max(m, o.to - o.from), 0) * 1000;
  const rows: [string, string, number][] = [
    ["Before the first capture", own ? "This feed carries no readable packet numbers, so gaps on the camera side cannot be seen." : r.before ? "The camera's own packet numbers have gaps, and the far side lacks the same packets." : "The camera's packet numbers run without a gap.", r.before],
    ["Too big for the path", r.size
      ? `Largest to arrive: ${n(r.size.passes)} bytes. Everything from ${n(r.size.fails)} up is gone.${r.size.named ? ` A router named the limit itself: ${n(r.size.named)}.` : r.size.icmpSeen ? " No router reported it (no ICMP “too big”)." : " This capture holds no ICMP, so it cannot tell whether a router reported it."}${r.size.firstFragments ? ` Of ${n(r.size.firstFragments)} only the first fragment arrived.` : ""}`
      : `${r.lost ? "Losses do not depend on size. " : ""}Packets of up to ${n(r.largestArrived)} bytes got through.`, r.causes.size],
    ["Link full", r.rate
      ? `A link of ${n(r.rate.kbps)} kbit/s ${r.rate.bufferSeen ? `with a ${n(r.rate.queueBytes / 1000)} kB buffer` : "that was full all the time"} explains the drops with a score of ${Math.round(r.rate.fit * 100)} out of 100. ${r.rate.riseMs > 30 ? `Delay rises by ${n(r.rate.riseMs)} ms: packets queue first.` : "Delay stays flat: the excess is cut off, not queued."}`
      : r.lost ? "The drops do not follow the load." : "No drops to explain.", r.causes.rate],
    ["Outages", r.outages.length ? `${n(r.outages.length)} time${r.outages.length > 1 ? "s" : ""} nothing arrived for 0.2 s or more. Longest: ${ms(longest)}.` : "No stretch of 0.2 s without arrivals while the camera was sending.", r.causes.outage],
    ["Scattered", r.causes.scatter ? `${(r.scatter * 100).toFixed(1)}% of the remaining packets, with no pattern in size or load.` : "None left unexplained.", r.causes.scatter],
  ];
  return (
    <div className="scroll">
      <table className="tests">
        <thead><tr><th>Checked</th><th>Packets</th><th>What the captures show</th></tr></thead>
        <tbody>{rows.map(([name, text, count]) => <tr key={name} className={count ? "hit" : ""}><td><b>{name}</b></td><td className="num">{n(count)}</td><td>{text}</td></tr>)}</tbody>
      </table>
    </div>
  );
}

export function wiresharkFilter(r: Report): string {
  const lost = r.match.sent.filter((p) => p.arrival === null);
  if (r.size) return `${r.ipHead === 20 ? "ip.len" : "ipv6.plen"} > ${r.size.passes - (r.ipHead === 20 ? 0 : 40)}`;
  const modulus = r.match.kind === "rtp" ? 65536 : 2 ** 31;
  const seqs = (r.finding === "before" ? r.match.gaps.map((g) => g.seq) : lost.map((p) => p.seq)).filter((q): q is number => q !== null).slice(0, 12);
  if (!seqs.length) return "";
  // Missing packets cannot be selected, so the filter shows their neighbours.
  const pick = r.finding === "before" ? seqs.flatMap((q) => [q - 1, q + 1]) : seqs;
  return `${r.match.kind === "rtp" ? "rtp.seq" : "srt.seqno"} in {${[...new Set(pick.map((q) => (q + modulus) % modulus))].join(", ")}}`;
}

export function LostPackets({ r }: { r: Report }) {
  const lost = r.match.sent.map((p, k) => ({ p, cause: r.cause[k] })).filter((x) => x.cause);
  const filter = wiresharkFilter(r);
  if (!lost.length && !filter) return null;
  return (
    <details>
      <summary>{lost.length ? `See the lost packets (${n(Math.min(40, lost.length))} of ${n(lost.length)})` : "See the gaps in Wireshark"}</summary>
      {filter && <p className="filter">Wireshark filter for the camera-side capture{r.finding === "before" ? ", showing the packets next to the gaps" : r.size ? "" : ", first 12"}: <code>{filter}</code> <CopyButton text={filter} label="Copy filter" /></p>}
      {lost.length > 0 && (
        <div className="scroll">
          <table>
            <thead><tr><th>Sent at, s</th><th>Packet number</th><th>Bytes</th><th>Cause</th></tr></thead>
            <tbody>{lost.slice(0, 40).map(({ p, cause }, k) => (
              <tr key={k}><td className="num">{(p.udp.t - r.start).toFixed(3)}</td><td className="num">{p.seq === null ? "none" : r.match.kind === "rtp" ? ((p.seq % 65536) + 65536) % 65536 : p.seq}</td><td className="num">{n(p.udp.size)}</td><td>{NAMES[cause!]}</td></tr>
            ))}</tbody>
          </table>
        </div>
      )}
    </details>
  );
}
