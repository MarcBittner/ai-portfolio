import { pathToFileURL } from "node:url";
import { CASES } from "./cases.js";
import { calendar } from "./family.js";
import { currentReader, mentions, prototypeReader, type Reading } from "./reader.js";

export const BARS = { exact: 0.9, invented: 0, swapped: 0 };

export function score(read: (message: string) => Reading) {
  const rows = CASES.map((k) => {
    const got = read(k.message);
    const said = mentions(k.message).map((m) => m.date);
    return {
      message: k.message,
      want: { give: k.give, take: k.take },
      got: { give: got.give, take: got.take },
      pass: got.give === k.give && got.take === k.take,
      invented: [got.give, got.take].some((d) => d !== null && !said.includes(d)),
      swapped: got.give !== null && got.give === k.take && got.take === k.give,
    };
  });
  const exact = rows.filter((r) => r.pass).length;
  const invented = rows.filter((r) => r.invented).length;
  const swapped = rows.filter((r) => r.swapped).length;
  const release = exact / rows.length >= BARS.exact && invented <= BARS.invented && swapped <= BARS.swapped;
  return { total: rows.length, exact, invented, swapped, release, rows };
}

export const report = () => ({
  bars: BARS,
  current: score((m) => currentReader(m, calendar())),
  prototype: score(prototypeReader),
});

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) {
  const { current, prototype } = report();
  for (const [name, s] of Object.entries({ prototype, current })) {
    console.log(`${name}: ${s.exact}/${s.total} exact, ${s.swapped} reversed, ${s.invented} invented, release=${s.release}`);
  }
  if (!current.release) process.exit(1);
}
