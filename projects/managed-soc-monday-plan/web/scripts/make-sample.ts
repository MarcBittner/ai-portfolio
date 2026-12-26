// Writes src/sample/alerts.csv: an invented week of alerts from a fixed seed. Run with `npm run sample`.
import { readFileSync, writeFileSync } from "node:fs";
import { readBook, writeTime } from "../src/parse.ts";
import { duties, replay } from "../src/replay.ts";
import { MINUTE, toUtc } from "../src/time.ts";
import { DEFAULTS, HOME_ZONE, SEVERITIES } from "../src/types.ts";

const WEEK = "2026-11-02";
const here = new URL("../src/sample/", import.meta.url);
const clients = readFileSync(new URL("clients.csv", here), "utf8");
const roster = readFileSync(new URL("roster.csv", here), "utf8");

let seed = 43;
const random = () => {
  seed = (seed + 0x6d2b79f5) | 0;
  let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
};
const between = (a: number, b: number) => a + random() * (b - a);
const pick = <T>(weights: [T, number][]): T => {
  let at = random() * weights.reduce((n, [, w]) => n + w, 0);
  for (const [value, w] of weights) if ((at -= w) < 0) return value;
  return weights[weights.length - 1][0];
};

// Hospitals wake at six: sign-ins, badge systems and scheduled jobs all start in that hour.
const HOURS = [4, 4, 4, 3, 3, 4, 9, 7, 7, 6, 6, 5, 5, 6, 6, 6, 5, 4, 4, 4, 4, 4, 4, 4];
const VOLUME: Record<string, number> = {
  "Marlbrook Health Plan": 150, "Fernhollow Regional Hospital": 128, "Kestrel Bay Medical Center": 118, "Ashcombe Community Hospitals": 124,
  "Tansley Clinic Group": 66, "Larkfield Digital Health": 58, "Wrenfield Behavioral Health": 52, "Dunmere Physicians": 41,
  "Pellworth Hospital Group": 96,
};
const RULES: [string, number][][] = [
  [["Ransomware behaviour on endpoint", 3], ["Domain admin added", 2], ["EHR service account used from new host", 2]],
  [["Mailbox forwarding rule created", 3], ["Credential dumping tool blocked", 2], ["Many failed sign-ins, then success", 3], ["Remote tool installed", 2]],
  [["New device on clinical network", 3], ["Unusual upload to cloud storage", 3], ["Macro blocked by EDR", 2], ["Expired account sign-in", 2]],
  [["Port scan from guest network", 2], ["Unwanted software removed", 3], ["Policy change on endpoint", 2]],
];
const MINUTES: [number, number][] = [[25, 45], [12, 24], [8, 18], [4, 10]];

interface Row { client: string; at: number; severity: number; rule: string; entity: string; minutes: number; incident: boolean }
const made: Row[] = [];
for (const [client, volume] of Object.entries(VOLUME)) {
  for (let i = 0; i < volume; i++) {
    const day = pick<number>([[0, 11], [1, 10], [2, 10], [3, 10], [4, 10], [5, 7], [6, 7]]);
    const hour = pick<number>(HOURS.map((w, h) => [h, w]));
    const severity = pick<number>([[0, 3], [1, 27], [2, 40], [3, 30]]);
    made.push({
      client, severity, at: day * 1440 + hour * 60 + Math.floor(random() * 60), rule: pick(RULES[severity]),
      entity: `${pick<string>([["WS", 6], ["SRV", 2], ["USR", 4]])}-${100 + Math.floor(random() * 800)}`,
      minutes: Math.round(between(...MINUTES[severity])), incident: random() < [0.5, 0.06, 0.01, 0][severity],
    });
  }
}

// The new client's travel rule is not tuned: staff on the VPN trip it again and again through the evening.
const NOISY = "Impossible travel sign-in";
for (const [day, users] of [[0, 6], [1, 8], [2, 8], [3, 7], [4, 5]]) {
  for (let u = 0; u < users; u++) {
    let at = day * 1440 + between(16.5 * 60, 20.5 * 60);
    const user = `USR-${900 + day * 12 + u}`;
    for (let n = 0; n < 5; n++) {
      made.push({ client: "Pellworth Hospital Group", severity: 1, at: Math.floor(at), rule: NOISY, entity: user, minutes: Math.round(between(8, 14)), incident: false });
      at += between(6, 13);
    }
  }
}
// One account is a real takeover: two harmless trips first, then a sign-in from the attacker 95 minutes later.
for (const [at, incident] of [[17 * 60 + 5, false], [17 * 60 + 19, false], [18 * 60 + 40, true]] as [number, boolean][]) {
  made.push({ client: "Pellworth Hospital Group", severity: 1, at: 2 * 1440 + at, rule: NOISY, entity: "USR-977", minutes: incident ? 40 : 9, incident });
}
made.sort((a, b) => a.at - b.at);

const quote = (s: string) => (/[",]/.test(s) ? `"${s.replaceAll('"', '""')}"` : s);
const write = (picked: (i: number) => string) =>
  ["id,client,opened,severity,rule,entity,minutes,outcome,picked_up",
    ...made.map((r, i) => [`A-${String(i + 1).padStart(4, "0")}`, r.client, writeTime(toUtc(WEEK, 0, HOME_ZONE) + r.at * MINUTE),
      SEVERITIES[r.severity], quote(r.rule), r.entity, r.minutes, r.incident ? "incident" : "benign", picked(i)].join(","))].join("\n") + "\n";

const { book, faults } = readBook({ alerts: write(() => ""), clients, roster });
if (!book) throw new Error(JSON.stringify(faults.slice(0, 5)));

// What was recorded: the same queue on a week that went a little differently. One evening analyst was off sick on
// Tuesday, handling times ran up to a third longer or shorter, and nobody clicks "pick up" at the exact minute.
const live = book.alerts.filter((a) => !book.clients.find((c) => c.name === a.client)!.planned);
const staff = duties(book.shifts, WEEK);
const sick = staff.findIndex((d) => d.us && d.from === toUtc("2026-11-03", 15 * 60, HOME_ZONE));
staff.splice(sick, 1);
const usOnly = new Set(book.clients.filter((c) => c.usOnly).map((c) => c.name));
const times = replay(
  live.map((a) => ({ opened: a.opened, severity: a.severity, minutes: a.minutes * between(0.67, 1.33), usOnly: usOnly.has(a.client) })),
  staff, 60 / DEFAULTS.queueMinutes, 0,
);
const recorded = new Map(live.map((a, i) => [a.id, writeTime(times[i] + between(0, 4) * MINUTE)]));
writeFileSync(new URL("alerts.csv", here), write((i) => recorded.get(`A-${String(i + 1).padStart(4, "0")}`) ?? ""));
console.log(`${made.length} alerts written`);
