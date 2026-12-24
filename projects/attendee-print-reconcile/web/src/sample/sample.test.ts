import { expect, it } from "vitest";
import { lookupBy } from "../engine/lookup";
import { markPrinted, reconcile } from "../engine/plan";
import { parseText, readFile } from "../engine/read";
import type { Answers, Table } from "../engine/types";
import { fresh, leftOver } from "../state";
import { EXPORTS, SAMPLE } from "./index";

const run = (exported: string, answers: Answers = {}, printed: Table = parseText(SAMPLE.printed)) => {
  const registration = readFile("registration", parseText(exported)), client = readFile("client", parseText(SAMPLE.client)), badges = readFile("printed", printed);
  const plan = reconcile({
    registration: registration.rows, client: client.rows, printed: badges.rows, unreadable: { registration: 0, printed: 0 },
    answers, rules: { titleReprint: "client", titleFrom: "client" },
  });
  return { plan, lookup: lookupBy("email", registration.rows, badges.rows, plan), byNumber: lookupBy("conf", registration.rows, badges.rows, plan) };
};
const named = (p: ReturnType<typeof run>["plan"], action: string) => p.people.filter((x) => x.action === action).map((x) => x.name).sort();

// By hand: each of these cases was put into the sample files on purpose, and this is the list of them.
it("walks the sample event from Friday's print to Tuesday's doors", () => {
  const { plan, lookup, byNumber } = run(SAMPLE.registration);
  expect(plan.questions.map((q) => q.title)).toEqual([
    "Is Priya Raman one person or two?", "Are Elena Costa and Elena Marchetti one person?", "Amara Nwosu is on the client's list and not registered. Print a badge?",
    "Is Tom Becker still coming?", "Is Robert Hale still coming?",
  ]);
  expect(named(plan, "new")).toEqual(["Anouk Visser", "David Lee", "Jamal Whitaker", "Sofia Lindgren"]);
  expect(named(plan, "reprint")).toEqual(["Dan Kim", "Ingrid Solberg", "José Muñoz", "Linda McAllister", "Philip Garrow"]);
  expect(named(plan, "pull")).toEqual(["Lucas Brandt", "Simone Carver", "Victor Tallis"]);
  expect(lookup).toEqual([
    { name: "Marcus Oyelaran", what: "no badge" }, { name: "Helen Stroud", what: "two badges" },
    { name: "Victor Tallis", what: "badge for someone not coming" }, { name: "Dan Kim", what: "two badges" },
  ]);
  // Kim's second registration has a second number, so his first badge stays on the table.
  expect(byNumber).toEqual([{ name: "Dan Kim", what: "two badges" }]);

  const [priya, elena, nwosu, becker, hale] = plan.questions.map((q) => q.id);
  const answers = { [priya]: "same", [elena]: "same", [nwosu]: "yes", [becker]: "yes", [hale]: "no" };
  const done = run(SAMPLE.registration, answers).plan;
  expect(done.questions).toEqual([]);
  // Printed Friday: 67. Off: Brandt, Carver, Tallis, Hale and Becker's second badge. On: the four new and Nwosu.
  expect(done.headcount).toBe(67 - 5 + 5);

  const table = markPrinted(done);
  expect(run(SAMPLE.registration, answers, table).plan.counts).toMatchObject({ new: 0, reprint: 0, pull: 0 });
  const tuesday = run(EXPORTS.tuesday.text, answers, table).plan;
  expect(tuesday.questions).toEqual([]);
  expect(named(tuesday, "new")).toEqual(["Oscar Lindqvist", "Robert Hale"]);
  expect(named(tuesday, "reprint")).toEqual(["Katherine Moyle"]);
  expect(named(tuesday, "pull")).toEqual(["Tom Becker"]);
});

it("refuses the export with a filter left on", () => {
  expect(run(EXPORTS.filtered.text).plan).toMatchObject({ incomplete: { missing: 65, printed: 67 }, counts: { pull: 0 } });
});

it("says which files still hold the sample when a visitor brings their own", () => {
  const w = fresh();
  expect(leftOver(w)).toEqual([]);
  w.files.registration = { name: "Tuesday", text: EXPORTS.tuesday.text, mapping: {} };
  expect(leftOver(w)).toEqual([]);
  w.files.registration = { name: "mine.csv", text: "First name,Last name,Status\nAnn,Bee,Accepted", mapping: {} };
  expect(leftOver(w)).toEqual(["client", "printed"]);
  w.files.client.text = w.files.printed.text = "";
  expect(leftOver(w)).toEqual([]);
});
