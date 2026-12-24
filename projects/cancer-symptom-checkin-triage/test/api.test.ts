import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { after, before, beforeEach, test } from "node:test";
import { createApp } from "../src/server/app.js";
import { MySqlStore } from "../src/server/mysql.js";
import { grades, seed } from "../src/server/seed.js";
import { CareService } from "../src/server/service.js";
import { MemoryStore } from "../src/server/store.js";

// Set TEST_DATABASE_URL to run the same tests against a real MySQL server.
const url = process.env.TEST_DATABASE_URL;
const store = url ? new MySqlStore(url) : new MemoryStore();
const app = createApp({ service: new CareService(store), reset: () => seed(store), ready: () => true, webDir: "src/web" });
let base = "";

before(async () => {
  if (store instanceof MySqlStore) await store.migrate();
  await new Promise<void>((r) => app.listen(0, r));
  base = `http://127.0.0.1:${(app.address() as AddressInfo).port}`;
});
beforeEach(() => seed(store));
after(async () => {
  app.close();
  if (store instanceof MySqlStore) await store.close();
});

async function gql(query: string, variables: object = {}) {
  const res = await fetch(`${base}/graphql`, { method: "POST", body: JSON.stringify({ query, variables }) });
  const body = (await res.json()) as { data?: any; errors?: { message: string }[] };
  return { data: body.data, error: body.errors?.[0].message };
}
const open = (actor: string, patient: string) =>
  gql("mutation($a: ID!, $p: ID!) { openRecord(actor: $a, patient: $p) { patient { name } checkins { id level } } }", { a: actor, p: patient });
const audit = async () => (await gql("{ audit { actor allowed action patientId } }")).data.audit;
const worklist = async (actor: string) =>
  (await gql("query($a: ID!) { worklist(actor: $a) { hidden rows { id level overdue patient { id region } } } }", { a: actor })).data.worklist;

test("the worklist puts red first and lists only the nurse's own clinic", async () => {
  const list = await worklist("nurse-us");
  assert.equal(list.rows[0].level, "red");
  assert.equal(list.rows[0].overdue, true);
  assert.ok(list.rows.every((r: any) => r.patient.region === "US"));
  assert.equal(list.hidden, 2);
});

test("a US record is refused outside the US and both outcomes are logged", async () => {
  assert.match((await open("eng-uk", "P1")).error!, /inside the US/);
  assert.equal((await open("eng-us", "P1")).data.openRecord.patient.name, "Maria Ellison");
  assert.deepEqual((await audit()).map((r: any) => r.allowed), [true, false]);
});

test("the handover note carries no name, symptom or temperature", async () => {
  const note = (await gql('mutation { handover(actor: "eng-us", patient: "P1") }')).data.handover as string;
  assert.match(note, /patient P1, check-in #\d+/);
  assert.match(note, /missed/);
  assert.doesNotMatch(note, /Maria|Ellison|Temperature|38\.4|Nausea|Tiredness/);
  assert.match((await gql('mutation { handover(actor: "eng-uk", patient: "P1") }')).error!, /Refused/);
});

test("a review made after the target still counts as missed", async () => {
  const id = (await worklist("nurse-us")).rows[0].id;
  await gql('mutation($i: Int!) { review(actor: "nurse-us", checkin: $i, note: "Called the patient") }', { i: id });
  assert.match((await gql('mutation { handover(actor: "eng-us", patient: "P1") }')).data.handover, /Review target: missed/);
});

test("a red check-in needs a note, closes once and only by an allowed nurse", async () => {
  const id = (await worklist("nurse-us")).rows[0].id;
  const review = (actor: string, note: string) =>
    gql("mutation($a: ID!, $i: Int!, $n: String!) { review(actor: $a, checkin: $i, note: $n) }", { a: actor, i: id, n: note });
  assert.match((await review("nurse-us", "")).error!, /needs a note/);
  assert.match((await review("nurse-uk", "Called the patient")).error!, /Refused/);
  assert.match((await review("eng-us", "Called the patient")).error!, /Only a nurse/);
  assert.equal((await review("nurse-us", "Called the patient, sent in")).data.review, true);
  assert.match((await review("nurse-us", "Called again today")).error!, /already reviewed/);
  assert.ok((await worklist("nurse-us")).rows.every((r: any) => r.id !== id));
});

test("a new check-in reaches the worklist", async () => {
  const sent = await gql(
    'mutation($g: GradesInput!) { submitCheckin(patient: "P2", temperature: 38.6, grades: $g) { id level } }',
    { g: grades({ diarrhoea: 3 }) },
  );
  assert.equal(sent.data.submitCheckin.level, "red");
  assert.ok((await worklist("nurse-us")).rows.some((r: any) => r.id === sent.data.submitCheckin.id));
});

test("the caregiver answer leaves out what the patient does not share", async () => {
  const view = () => gql('{ caregiverView(patient: "P1") { symptoms { level reasons } nextAppointment } }');
  assert.equal((await view()).data.caregiverView.symptoms.level, "red");
  await gql('mutation { setSharing(patient: "P1", symptoms: false, appointments: false) }');
  assert.deepEqual((await view()).data.caregiverView, { symptoms: null, nextAppointment: null });
});

test("more than one field per request is refused", async () => {
  assert.match((await gql("{ a: audit { id } b: audit { id } }")).error!, /One field/);
});
