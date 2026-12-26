import { applyPatch, parsePatch } from "diff";
import { RULES } from "./engine.ts";
import type { Files } from "./types.ts";

const clean = (name: string | undefined) => (name ?? "").replace(/\t.*$/, "").replace(/^[ab]\//, "");

/** Turns the output of `git diff main...branch` into the changed files in full. */
export function fromPatch(base: Files, text: string): Record<string, string | null> {
  if (/^similarity index 100%$/m.test(text.replace(/\r/g, ""))) throw new Error("A file in this diff was only renamed. Use git diff --no-renames, which lists such a file in full.");
  let parts;
  try {
    parts = parsePatch(text.replace(/\r\n/g, "\n"));
  } catch (e) {
    throw new Error(`This is not a git diff: ${(e as Error).message.slice(0, 160)}`);
  }
  const out: Record<string, string | null> = {};
  for (const p of parts.filter((x) => x.hunks.length)) {
    const from = clean(p.oldFileName), to = clean(p.newFileName);
    if (from === RULES || to === RULES) throw new Error("This diff changes rules.ts. The team's rules are not part of a branch.");
    const fresh = from === "/dev/null";
    if (!fresh && !Object.hasOwn(base, from)) throw new Error(`${from} is not in the shared code. Add the file there first.`);
    const done = applyPatch(fresh ? "" : base[from], p);
    if (done === false) throw new Error(`The diff does not fit ${from} in the shared code.`);
    if (to === "/dev/null") out[from] = null;
    else {
      out[to] = done;
      if (!fresh && from !== to) out[from] = null;
    }
  }
  if (!Object.keys(out).length) throw new Error("There is no changed file in this text. Paste the output of git diff.");
  return out;
}
