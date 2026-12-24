import type { Check } from "./change";
import { clock } from "./site";
import type { Change, Health } from "./types";

export const lasting = (seconds: number) =>
  seconds < 60 ? `${seconds} s` : seconds % 60 ? `${Math.floor(seconds / 60)} min ${seconds % 60} s` : `${seconds / 60} min`;

const some = (names: string[]) =>
  names.length === 1 ? names[0] : names.length === 2 ? `${names[0]} and ${names[1]}` : `${names[0]} and ${names.length - 1} more`;

const joined = (xs: (string | number)[], word = "and") => (xs.length === 1 ? `${xs[0]}` : `${xs.slice(0, -1).join(", ")} ${word} ${xs[xs.length - 1]}`);
const count = (n: number) => `${n} service${n === 1 ? "" : "s"}`;
const lineList = (ns: number[]) => `line${ns.length === 1 ? "" : "s"} ${joined(ns)}`;
const them = (n: number) => (n === 1 ? "it" : "them");
const capital = (s: string) => s[0].toUpperCase() + s.slice(1);

export function afterwards(h: Health, before?: Health): string {
  if (h.level === "ok") return "Works";
  if (h.level === "down" && before?.level === "down") return "Still down";
  const [r] = h.reasons;
  const word = h.level === "down" ? "Down" : "Unreliable";
  return r.delay ? `${word} after ${lasting(r.delay)}` : word;
}

export function headline(c: Check, change: Change): { title: string; text: string } {
  if (c.verdict === "stop") {
    if (c.lockout) {
      const { broke } = c.steps.find((s) => s.n === c.lockout!.n)!;
      const down = broke.filter((s) => c.after.some((h) => h.service === s && h.level === "down"));
      const lost = c.steps.filter((s) => s.kind === "lost").length;
      return {
        title: `Do not paste this. Line ${c.lockout.n} ${down.length ? `takes down ${count(down.length)} and ` : ""}cuts you off.`,
        text: `Your own session to ${joined(c.lockout.all)} dies with line ${c.lockout.n}${lost ? `, so the last ${lost === 1 ? "line never arrives" : `${lost} lines never arrive`}` : ""}, and neither does an undo.`,
      };
    }
    if (c.worse.length) {
      const [first] = [...c.worse].sort((a, b) => Number(b.level === "down") - Number(a.level === "down"));
      const { delay, text } = first.reasons[0];
      return {
        title: `Do not paste this. ${some([first.service, ...c.worse.filter((w) => w !== first).map((w) => w.service)])} ${first.level === "down" ? "would stop" : "would break up"}.`,
        text: `${text}.${delay ? ` All looks fine at first: it fails about ${lasting(delay)} after you paste, when you have walked away.` : ""}`,
      };
    }
    if (c.refused.length)
      return { title: `The switch would refuse ${lineList(c.refused.map((s) => s.n))}.`, text: `${c.refused[0].note} Later lines would then land in the wrong place.` };
    return { title: `This breaks nothing, but ${change.goal} still does not work.`, text: `${c.goalWhy!.text}.` };
  }
  if (c.verdict === "unknown" && !c.unjudged.length)
    return { title: "This needs your own eyes.", text: `${c.blind[0]} So this tool does not say go.` };
  if (c.verdict === "unknown")
    return { title: `${capital(lineList(c.unjudged.map((s) => s.n)))} need${c.unjudged.length === 1 ? "s" : ""} your own eyes.`, text: `${c.unjudged[0].note} The other lines break nothing, but this tool does not say go to a change it only half understands.` };
  if (c.verdict === "hold") {
    const shoots = some(c.window.blocking.map((s) => s.name));
    const s = c.window.blocking.length === 1 ? "s" : "";
    const why = c.guard.length ? `If it goes wrong, ${joined(c.guard)} restart${c.guard.length === 1 ? "s" : ""}, and ${shoots} need${s} ${them(c.guard.length)}` : `It touches equipment that ${shoots} need${s}`;
    const text = `${why}. You want ${c.need.total} free minutes: ${c.need.paste} to paste, ${c.need.watch} to watch, ${c.need.undo} ${c.guard.length ? "for the restart" : "to undo"}.`;
    return c.window.start === null
      ? { title: "Right commands, but no gap is left today.", text }
      : { title: `Right commands, wrong moment. Wait until ${clock(c.window.start)}.`, text };
  }
  if (c.verdict === "empty")
    return /^\s*! left out:/m.test(change.text)
      ? { title: "The safe version of this change is not to make it.", text: "The lines that would change a switch hurt something that works today, so they are left out." }
      : { title: "Nothing here changes a switch.", text: "Type or paste commands to see what they would do." };
  return {
    title: "Go. This can go in now.",
    text: c.guard.length || c.touched.length
      ? `No shoot on today's list needs ${c.guard.length ? joined(c.guard, "or") : "the equipment it touches"} in the next ${c.need.total} minutes.`
      : "It touches nothing that carries a service on your list.",
  };
}
