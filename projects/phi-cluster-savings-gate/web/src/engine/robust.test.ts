import { expect, it } from "vitest";
import { parseProposals } from "./input";
import { evaluate, prepare } from "./plan";
import { sample } from "../sample";

it("answers or explains, and never hangs, when a patch puts a wrong value in any field", () => {
  const p = prepare(sample);
  const wrong = [null, "x", -1, 1e9, [], {}, "0", true];
  const paths = (o: any, at: (string | number)[] = []): (string | number)[][] =>
    o && typeof o === "object" ? Object.keys(o).flatMap((k) => [[...at, k], ...paths(o[k], [...at, k])]) : [];
  let answered = 0;
  let refused = 0;
  for (const c of parseProposals(sample.proposals)) {
    for (const path of paths(c.patches)) {
      if (path.length < 2 || ["kind", "metadata"].includes(String(path[1]))) continue;
      for (const v of wrong) {
        const patches = structuredClone(c.patches) as any;
        const last = path.slice(0, -1).reduce((o, k) => o[k], patches);
        last[path.at(-1)!] = v;
        try {
          expect(Number.isFinite(evaluate(p, [{ ...c, patches }]).saving)).toBe(true);
          answered++;
        } catch (e) {
          if ((e as Error).name === "AssertionError") throw new Error(`${path.join(".")} = ${JSON.stringify(v)}: ${(e as Error).message}`);
          refused++;
        }
      }
    }
  }
  expect(Math.min(answered, refused)).toBeGreaterThan(0);
}, 60000);
