// Runs the calculator's own functions (tests/vendor, MIT) over every combination of the four
// values it takes, and prints one line each: client kdc server domain ticket session.
import { readFileSync } from "node:fs";

const html = readFileSync(new URL("./vendor/etype-calc.html", import.meta.url), "utf8");
const cut = (from, to) => html.slice(html.indexOf(from), html.indexOf(to));
const code = cut("const AES_SHA2_BITS", "const CHECKBOX_VALUES")
  + cut("function checkAesSk", "function calculate");
const { findMaxEtype } = new Function(code + "; return { findMaxEtype };")();

const values = [...Array(16).keys()].map((n) => n * 4); // subsets of 0x04 0x08 0x10 0x20
const lines = [];
for (const client of values) for (const kdc of values) for (const server of values) {
  for (const domain of values) {
    // The same steps as the page's calculate() for an ordinary service ticket.
    const s = client === 0 ? domain : client;
    const k = kdc === 0 ? domain : kdc;
    const t = server === 0 ? domain : server;
    lines.push([client, kdc, server, domain, findMaxEtype([t, k]), findMaxEtype([t, k, s], true)]
      .join(" "));
  }
}
console.log(lines.join("\n"));
