// Every sentence the page builds from a verdict.
import { afterAsks, centsOne, type Ask, type Brief, type Dated, type Dir, type Fault, type Fix, type Kept, type PhotoSet, type Verdict, validDay, wholeMonths } from "./rules";

const MONTH = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export const day = (d: string) => `${Number(d.slice(8, 10))} ${MONTH[Number(d.slice(5, 7)) - 1]} ${d.slice(0, 4)}`;
export const usd = (cents: number) => "$" + (cents / 100).toFixed(2);
export const count = (n: number, one: string, many = one + "s") => `${n} ${n === 1 ? one : many}`;
const orList = (a: string[]) => (a.length < 2 ? a.join("") : a.slice(0, -1).join(", ") + " or " + a[a.length - 1]);

export const TRAY = { recent: "New selfies", pose: "Head turns", old: "Old photos" } as const;
export const WAY: Record<Dir, string> = { left: "to their left", right: "to their right", up: "up", down: "down" };

export function faultText(f: Fault, b: Brief): string {
  switch (f.code) {
    case "out": return "Taken out by you";
    case "not-measured": return "The face has not been measured yet";
    case "no-face": return "No face found";
    case "many-faces": return `${f.n} faces in the picture`;
    case "small-face": return `The face fills only ${f.n}% of the height`;
    case "small": return `Shortest side ${f.n} pixels, the brief wants ${b.minSide}`;
    case "blurred": return "Blurred";
    case "dark": return "Too dark";
    case "bright": return `${f.n}% of the face is burnt out`;
    case "same-picture": return `Same picture as photo ${f.no}`;
    case "no-camera-day": return "No camera date, so no proof that it was taken the day it was sent";
    case "other-day": return `Taken on ${day(f.day!)}, not on the day it was sent`;
    case "not-facing": return "Not facing the camera";
    case "small-turn": return `Head turned ${f.n}°, the brief wants ${b.turn}°`;
    case "same-turn": return "This direction is already covered";
    case "no-date": return "No date at all";
    case "typed-only": return "Only a typed date, no proof in the file";
    case "typed-after-copy": return `Typed date is later than the copy, received ${day(f.day!)}`;
    case "copy-refused": return "Chat-app copy, the brief does not take them";
    case "copy-age": return `Chat-app copy: it does not prove the person was ${b.minAge}`;
    case "print": return `Camera date is ${day(f.day!)}, long after the typed date: perhaps a picture of a print`;
    case "future": return `Camera date ${day(f.day!)} is in the future`;
    case "too-old": return `Taken ${day(f.day!)}, more than ${b.yearsBack} years ago`;
    case "minor": return `Taken ${day(f.day!)}, before the ${ordinal(b.minAge)} birthday: delete`;
    case "today": return "Taken on the day it was sent, not an old photo";
    case "over": return "Good, but more than the brief takes";
  }
}
export const ordinal = (n: number) => n + (n % 100 > 10 && n % 100 < 14 ? "th" : ["th", "st", "nd", "rd"][n % 10] ?? "th");

export function dateText(d: Dated): string {
  if (d.kind === "camera") return `Camera date ${day(d.from!)}`;
  if (d.kind === "name") return `File name says ${day(d.from!)}, as typed`;
  if (d.kind === "copy") return `Not later than ${day(d.to!)}`;
  return "No proof";
}
export const keptText = (k: Kept) =>
  k.role === "old" ? dateText(k.date!) : k.role === "pose" ? `Turned ${WAY[k.dir!]}` : "Facing the camera, taken that day";

export function fixText(f: Fix): string {
  const n = `Photo ${f.photo.no}`;
  if (f.code === "date") return `${n}: typed date ${day(f.from)} becomes ${day(f.to)}, the day the camera saved.`;
  if (f.code === "direction") return `${n}: labelled as turned ${WAY[f.from as Dir]}, but the head turns ${WAY[f.to as Dir]}. Label changed, as with a mirrored selfie.`;
  return `${n}: no use under "${TRAY[f.from as keyof typeof TRAY]}", moved to "${TRAY[f.to as keyof typeof TRAY]}".`;
}

export function rangeText(a: Ask, v: Verdict, b: Brief): string {
  const r = [a.before && `on or before ${day(a.before)}`, a.after && `on or after ${day(a.after)}`].filter(Boolean) as string[];
  if (r.length) return `taken ${r.join(" or ")}`;
  return `taken from ${day(v.window.from)} to ${day(v.window.to)}${a.apart ? `, with ${b.gapMonths} months between the two` : ""}`;
}
export function askText(a: Ask, v: Verdict, b: Brief): string {
  if (a.kind === "selfie") return "A new selfie, facing the camera.";
  if (a.kind === "turn") return `A new selfie with the head turned ${orList(a.dirs!.map((d) => WAY[d]))}.`;
  if (a.kind === "old") return `An old photo ${rangeText(a, v, b)}.`;
  return `The original file of photo ${a.no}, or another photo ${rangeText(a, v, b)}.`;
}

/** What somebody sees who believes every typed date and does not open the files. */
export function looksComplete(set: PhotoSet, b: Brief): boolean {
  const n = (t: string) => set.photos.filter((p) => p.tray === t).length;
  const d = set.photos.filter((p) => p.tray === "old").map((p) => p.typed ?? p.m.camera?.slice(0, 10)).filter(validDay).sort();
  return n("recent") >= b.recentMin && n("pose") >= b.poseMin && n("old") >= b.oldMin && d.length > 1 && wholeMonths(d[0], d[d.length - 1]) >= b.gapMonths;
}

export function headline(v: Verdict): string {
  if (v.state === "pay") return `Pay ${count(v.kept.length, "photo")}: ${usd(v.cents)}`;
  if (v.state === "ask") return `Not complete yet. Ask for ${count(v.asks.length, "photo")}.`;
  if (v.state === "wait") return "No verdict yet: some faces are not measured";
  return v.minor ? "Close this set: the person is too young" : "Close this set: nothing they send can complete it";
}

export function why(set: PhotoSet, v: Verdict, b: Brief): string {
  if (v.state === "wait") return "The face model did not load or did not run. Press the button to measure again.";
  if (v.minor) return `Born ${day(set.birth)}. The project takes people from ${b.minAge} years.`;
  if (v.state === "close")
    return `The ${ordinal(b.minAge)} birthday was ${day(v.window.from)}. Photos from before it may not be used, and the brief wants ${b.gapMonths} months between the oldest and the newest. Invite this person again from ${day(v.openFrom!)}.`;
  const n = (r: string) => v.kept.filter((k) => k.role === r).length;
  if (v.state === "pay") {
    const left = v.out.length ? ` ${count(v.out.length, "photo")} ${v.out.length === 1 ? "is" : "are"} left out. The set is complete without ${v.out.length === 1 ? "it" : "them"}, so nobody has to send anything.` : "";
    return `${count(n("recent"), "new selfie")}, ${count(n("pose"), "head turn")} and ${count(n("old"), "old photo")} count. The old ones span ${count(v.gap.months, "month")}.${left}`;
  }
  const s: string[] = [];
  const claimed = looksComplete(set, b);
  if (claimed) s.push("By tray and typed date this set looks complete.");
  if (v.gap.from && v.gap.to && !v.gap.ok) s.push(`${claimed ? "But the" : "The"} files prove only ${count(v.gap.months, "month")} between the oldest and the newest old photo. The brief wants ${b.gapMonths}.`);
  const lack = [["recent", b.recentMin, "new selfie", "new selfies"], ["pose", b.poseMin, "head turn", "head turns"], ["old", b.oldMin, "old photo", "old photos"]] as const;
  for (const [r, min, one, many] of lack) if (n(r) < min) s.push(`${n(r)} of ${min} ${min === 1 ? one : many} can be used.`);
  return s.join(" ");
}

export function worth(v: Verdict, b: Brief): string {
  const early = usd(afterAsks(v, b, true)), late = usd(afterAsks(v, b, false));
  const n = count(v.kept.length + v.asks.length, "photo");
  return v.bonus && b.bonusPct ? `Then ${n} are paid: ${early} if the answer comes before ${day(b.deadline)}, ${late} after.` : `Then ${n} are paid: ${late}. The bonus deadline has passed.`;
}

const ageAt = (birth: string, d: string) => Math.floor(wholeMonths(birth, d) / 12);
const cell = (x: string | number) => {
  const s = String(x);
  // A spreadsheet runs a cell that starts with one of these; file names come from strangers.
  const t = /^[=+\-@\t\r]/.test(s) ? "'" + s : s;
  return /[",\n\r]/.test(t) ? `"${t.replaceAll('"', '""')}"` : t;
};
export function labelSheet(set: PhotoSet, v: Verdict, b: Brief): string {
  const rows: (string | number)[][] = [["set", "photo", "file", "use", "direction", "taken", "date_proof", "age", "pay_usd"]];
  for (const k of [...v.kept].sort((a, z) => a.photo.no - z.photo.no)) {
    const exact = k.date!.from, d = exact ?? k.date!.to!;
    rows.push([set.id, k.photo.no, k.photo.file, k.role, k.dir ?? "", (exact ? "" : "until ") + d, k.date!.kind === "copy" ? "chat copy" : k.date!.kind === "name" ? "file name" : "camera",
      (exact ? "" : "at most ") + ageAt(set.birth, d), (centsOne(b, v.bonus) / 100).toFixed(2)]);
  }
  for (const o of v.out) rows.push([set.id, o.photo.no, o.photo.file, v.erase.includes(o.photo) ? "delete" : "not used", "", "", faultText(o.faults[0], b), "", "0.00"]);
  return rows.map((r) => r.map(cell).join(",")).join("\r\n") + "\r\n";
}
