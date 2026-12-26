import { expect, test } from "vitest";
import { best, dates, openings, whyNot } from "./plan";
import { readSite } from "./site";

test("a site at the limits is answered in seconds", () => {
  const people = Array.from({ length: 14 }, (_, i) => `P${i} | - | -`), things = Array.from({ length: 8 }, (_, i) => `T${i}`);
  const ways: string[] = [];
  for (let i = 0; i < 8; i++) { ways.push(`A${i} | doors | a | Outside | R${i} | anyone | 5 | -`); for (let k = 0; k < 10; k++) ways.push(`B${i}_${k} | network | b | R${i} | ${k === 9 ? `T${i}` : `M${i}_${k}`} | anyone | 5 | ${k ? `M${i}_${Math.min(k - 1, 8)}` : "-"}`); }
  const fixes = Array.from({ length: 24 }, (_, i) => `F${i} | B${i % 8}_${i % 10}; B${(i * 3 + 1) % 8}_${(i * 7) % 10} | - | x | ${i * 3} | ${1000 + ((i * 377) % 900)} | ${i % 3 ? 0 : 40} | ${i % 7} | -`);
  const { site, problems } = readSite(["[people]", ...people, "[things]", ...things, "[ways]", ...ways, "[fixes]", ...fixes].join("\n"));
  expect(problems).toEqual([]);
  const t = performance.now(), w = { day: 40, minutes: 50, weeks: 26, must: [], out: [] }, p = best(site!, w);
  dates(site!, w);
  site!.fixes.forEach((_, i) => whyNot(site!, w, p, i));
  expect(performance.now() - t).toBeLessThan(15000);
  if (p.ok) expect(openings(site!, [...p.keep.filter((i) => site!.fixes[i].days <= 40), ...p.stopgaps])).toEqual([]);
}, 60000);
