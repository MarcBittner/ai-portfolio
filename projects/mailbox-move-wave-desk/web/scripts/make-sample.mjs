// Writes the four sample exports. Run with `npm run sample`; the output is committed.
import { writeFileSync } from "node:fs";

let seed = 20270205;
const rnd = () => {
  seed = (seed * 1103515245 + 12345) & 0x7fffffff;
  return (seed >> 8) / 0x7fffff;
};
const int = (a, b) => a + Math.floor(rnd() * (b - a + 1));
const pick = (list) => list[Math.floor(rnd() * list.length)];
const some = (list, n) => {
  const rest = [...list], out = [];
  while (out.length < n && rest.length) out.push(rest.splice(Math.floor(rnd() * rest.length), 1)[0]);
  return out;
};

const D = "aerofab.example";
const FIRST = "Ada Ben Cleo Dan Esra Finn Gita Hugo Iris Jon Kaya Leo Mina Noah Orla Paz Quin Rosa Sami Tess Uma Vic Wren Yara Zane".split(" ");
const LAST = "Abbot Bright Calder Dorsey Egan Farrow Grady Hale Ivers Joyce Kerr Lowell Marsh Nolan Ortega Pryor Reyes Stroud Tilley Usher Vance Weller Yates".split(" ");
const DEPTS = { IT: [8, 1], HR: [6, 1], Executive: [5, 1], Contracts: [12, 2], Finance: [12, 2], Programs: [14, 3], Quality: [13, 3], "Supply Chain": [14, 4], Engineering: [34, 5] };

const boxes = [], perms = [], members = [], usage = [];
const by = {};
let n = 0;
for (const [dept, [count, wave]] of Object.entries(DEPTS)) {
  by[dept] = [];
  for (let i = 0; i < count; i++, n++) {
    const first = FIRST[n % FIRST.length], last = LAST[(n * 7 + 3) % LAST.length];
    const address = `${first}.${last}@${D}`.toLowerCase();
    boxes.push([address, `${first} ${last}`, "UserMailbox", dept, (int(20, 480) / 10).toFixed(1), int(4, 60), dept === "Engineering" && i < 12 ? 4 : wave]);
    by[dept].push(address);
  }
}
const shared = (local, name, dept, wave, type = "SharedMailbox") => {
  boxes.push([`${local}@${D}`, name, type, dept, type === "RoomMailbox" ? "0.2" : (int(30, 460) / 10).toFixed(1), type === "RoomMailbox" ? 1 : int(8, 90), wave]);
  return `${local}@${D}`;
};
const grant = (mailbox, who, right, days) => {
  for (const r of [right].flat()) perms.push([mailbox, who, r, "False", "False"]);
  if (days > 0) usage.push([mailbox, who, days]);
};
const FULL = ["FullAccess", "SendAs"];

// Three contract teams cut across every department: this is what a department plan misses.
const teams = ["kestrel", "osprey", "merlin"];
const team = {};
teams.forEach((t, i) => {
  const third = (d) => by[d].filter((_, j) => j % 3 === i);
  team[t] = [...third("Engineering"), ...third("Programs"), ...third("Quality"), ...third("Contracts").slice(0, 3), ...third("Supply Chain").slice(0, 3)];
  const box = shared(`program-${t}`, `Program ${t[0].toUpperCase()}${t.slice(1)}`, "Programs", 3);
  for (const p of team[t]) grant(box, p, FULL, int(22, 64));
  const doc = shared(`${t}-drawings`, `${t[0].toUpperCase()}${t.slice(1)} drawing release`, "Engineering", 5);
  for (const p of [...third("Engineering").slice(0, 7), ...third("Quality")]) grant(doc, p, FULL, int(15, 60));
});

const proposals = shared("proposals", "Proposals", "Contracts", 2);
const capture = `grp-capture@${D}`, proposalTeam = `grp-proposal-team@${D}`;
perms.push([proposals, proposalTeam, "FullAccess", "False", "False"], [proposals, proposalTeam, "SendAs", "False", "False"]);
members.push([proposalTeam, capture]);
for (const p of by.Contracts.slice(0, 5)) { members.push([proposalTeam, p]); usage.push([proposals, p, int(30, 60)]); }
for (const p of by.Programs.slice(0, 4)) { members.push([capture, p]); usage.push([proposals, p, int(8, 30)]); }

const rfq = shared("rfq", "Supplier quotes", "Supply Chain", 4);
for (const p of by["Supply Chain"]) grant(rfq, p, FULL, int(20, 64));
for (const p of by.Contracts.slice(9)) grant(rfq, p, FULL, int(10, 30));
const ap = shared("ap-invoices", "Supplier invoices", "Finance", 2);
for (const p of by.Finance.slice(0, 8)) grant(ap, p, FULL, int(40, 64));
for (const p of by["Supply Chain"].slice(9)) grant(ap, p, "FullAccess", int(12, 40));
const billing = shared("billing", "Customer billing", "Finance", 2);
for (const p of by.Finance.slice(5)) grant(billing, p, FULL, int(30, 64));
for (const p of by.Contracts.slice(9)) grant(billing, p, "SendAs", int(10, 25));
const payroll = shared("payroll", "Payroll", "Finance", 2);
for (const p of [...by.Finance.slice(9), ...by.HR.slice(0, 2)]) grant(payroll, p, FULL, int(20, 50));
const careers = shared("careers", "Careers", "HR", 1);
for (const p of by.HR) grant(careers, p, FULL, int(25, 60));
const help = shared("helpdesk", "Helpdesk", "IT", 1);
for (const p of by.IT) grant(help, p, FULL, int(40, 64));
const export_ = shared("export-control", "Export control requests", "Contracts", 2);
for (const p of [...by.Contracts.slice(6, 9), by.Quality[0], by.Engineering[1], by.Programs[2]]) grant(export_, p, FULL, int(12, 45));
const audits = shared("customer-audits", "Customer audits", "Quality", 3);
for (const p of [...by.Quality.slice(0, 5), ...by.Programs.slice(5, 7)]) grant(audits, p, FULL, int(8, 35));
const front = shared("front-desk", "Front desk", "HR", 1);
for (const p of by.HR.slice(3)) grant(front, p, "FullAccess", int(30, 64));
shared("room-hangar", "Hangar conference room", "Executive", 1, "RoomMailbox");
shared("room-east", "East meeting room", "Executive", 1, "RoomMailbox");

// Assistants outside the executive wave.
by.Executive.forEach((boss, i) => {
  const helper = [by.HR[5], by.Programs[8], by.Contracts[11], by.Finance[11], by.HR[4]][i];
  grant(boss, helper, "Calendar:Editor", int(45, 64));
  if (i % 2 === 0) perms.push([boss, helper, "SendOnBehalf", "False", "False"]);
});

// Old access nobody uses: real exports are full of it.
const people = boxes.filter((b) => b[2] === "UserMailbox").map((b) => b[0]);
const sharedBoxes = boxes.filter((b) => b[2] === "SharedMailbox").map((b) => b[0]);
const has = new Set(perms.map((p) => p[0] + p[1]));
for (const box of sharedBoxes)
  for (const p of some(people, int(1, 4))) if (!has.has(box + p)) grant(box, p, "FullAccess", pick([0, 0, 0, 1, 2]));

// Noise every export carries.
boxes.push([`svc-journal@${D}`, "Journal archive service", "UserMailbox", "IT", "0.4", 2, 1]);
for (const b of [...people, ...sharedBoxes]) {
  perms.push([b, "NT AUTHORITY\\SELF", "FullAccess, ReadPermission", "False", "False"]);
  perms.push([b, `svc-journal@${D}`, "FullAccess", "False", "False"]);
}
for (const b of some(sharedBoxes, 5)) perms.push([b, `S-1-5-21-1004336348-1177238915-682003330-${int(1100, 9800)}`, "FullAccess", "False", "False"]);
perms.push([payroll, by.IT[2], "FullAccess", "False", "False"], [payroll, by.IT[2], "FullAccess", "False", "True"]);
for (const p of by.IT.slice(0, 3)) perms.push([by.Executive[0], p, "Calendar:Reviewer", "False", "False"]);

// Two shared mailboxes carry an item too large to move.
const big = (address, mb) => { boxes.find((b) => b[0] === address)[5] = mb; };
big(help, 212);
big(`merlin-drawings@${D}`, 187);
boxes.find((b) => b[0] === rfq)[4] = "61.4";

const csv = (head, rows) => [head, ...rows.map((r) => r.map((c) => (/[",]/.test(String(c)) ? `"${String(c).replaceAll('"', '""')}"` : c)).join(","))].join("\n") + "\n";
const out = (name, text) => writeFileSync(new URL(`../src/sample/${name}`, import.meta.url), text);
out("mailboxes.csv", csv("Address,DisplayName,Type,Department,SizeGB,LargestItemMB,Wave", boxes));
out("permissions.csv", csv("Mailbox,Trustee,AccessRights,IsInherited,Deny", perms));
out("members.csv", csv("Group,Member", members));
out("usage.csv", csv("Mailbox,Delegate,DaysUsed", usage));
if (new Set(boxes.map((b) => b[0])).size !== boxes.length) throw new Error("duplicate address in the sample");
