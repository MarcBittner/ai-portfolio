import type { Report } from "../engine/diagnose";

const n = (x: number) => Math.round(x).toLocaleString("en-US");

/** One line on whether the last change did its job. */
export function progress(before: Report, now: Report): string {
  const good = now.finding === "clean" || now.finding === "repaired";
  const tail = good ? "" : " The feed now shows the next fault.";
  if (before.finding === "size")
    return now.causes.size ? `The packet size change did not take: ${n(now.causes.size)} packets are still too big.`
      : `The packet size change worked: no packet was lost to its size. The link now gets ${n(now.sentKbps)} kbit/s; before, only ${n((before.arrived / before.sent) * 100)}% of packets got through.${tail}`;
  if (before.finding === "rate")
    return now.causes.rate ? `The link is still full: ${n(now.causes.rate)} packets dropped, ${n(before.causes.rate)} before.`
      : `The bitrate change worked: ${n(before.sentKbps)} kbit/s before, ${n(now.sentKbps)} now, and none dropped by a full link.${tail}`;
  if (before.finding === "radio")
    return good ? `The change worked: ${n(before.lost)} packets stayed lost before, none now.` : `Not fixed yet: ${n(now.missing)} packets are still missing, ${n(before.lost)} before.`;
  if (before.finding === "before")
    return now.before ? `The camera side still loses packets: ${n(now.before)} now, ${n(before.before)} before.` : `The camera side is clean now.${tail}`;
  return good ? "Still good." : "This feed was good in the round before.";
}
