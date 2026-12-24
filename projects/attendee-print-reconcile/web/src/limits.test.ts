import { expect, it } from "vitest";
import { compute, fresh, MAX_ROWS } from "./state";

const FIRST = "Adam Berta Carl Dora Emil Frida Georg Hanna Ivan Jutta Klaus Lotte Milan Nina Otto Petra Quirin Rosa Sven Tilda".split(" ");
const STARTS = "Bal Cor Dun Fer Gar Hol Jen Kir Lam Mor Nor Pel Rad Sto Tav Ulm Ver Wex Yar Zim".split(" ");
const ENDS = "berg dorf feld gate ham ington kamp ley mark ner quist rop sen ton vard wick yer zak ow ash".split(" ");
const guest = (i: number) => ({
  first: FIRST[i % 20], last: STARTS[Math.floor(i / 20) % 20] + ENDS[Math.floor(i / 400) % 20], company: `Firm ${i % 97}`, email: `guest${i}@mail.example`,
});
const all = Array.from({ length: MAX_ROWS }, (_, i) => guest(i));

// The time a person would sit through is the limit; the page itself is far quicker than this on a laptop.
it("compares the largest files it accepts without hanging, also when the badges carry no number", () => {
  const w = fresh();
  w.files.registration.text = "First Name,Last Name,Company,Email,Status\n" + all.map((g) => `${g.first},${g.last},${g.company},${g.email},Accepted`).join("\n");
  w.files.printed.text = "Name,Company,Email\n" + all.map((g) => `${g.first} ${g.last},${g.company},${g.email}`).join("\n");
  w.files.client.text = "Name,Company\n" + all.map((g) => `${g.first} ${g.last},${g.company}`).join("\n");
  const start = performance.now();
  const { plan } = compute(w);
  console.log(`${MAX_ROWS} rows in each file: ${Math.round(performance.now() - start)} ms`);
  expect(performance.now() - start).toBeLessThan(10_000);
  expect(plan!.accounts.registration.badge + plan!.accounts.registration.ask).toBe(MAX_ROWS);
}, 600_000);
