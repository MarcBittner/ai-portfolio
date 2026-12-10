import assert from "node:assert/strict";
import { test } from "node:test";
import { buildApp } from "../src/app";
import { check } from "../src/check";
import { Chat } from "../src/llm";
import { readWithRules } from "../src/rules";
import { ROLL, SAMPLES } from "../src/samples";
import { Office } from "../src/store";

const sample = (id: string) => SAMPLES.find((s) => s.id === id)!.text;
const read = (id: string) => check(sample(id), readWithRules(sample(id)), null, ROLL);
const field = (id: string, f: string) => read(id).fields.find((x) => x.field === f)!;
const noModel: Chat = async () => {
  throw new Error("no model was available");
};

test("only the clean deed is ready; the other four go to a clerk", () => {
  assert.deepEqual(SAMPLES.map((s) => read(s.id).status), ["ready", "review", "review", "review", "review"]);
});

test("each unclear deed is queued for the right reason", () => {
  assert.equal(field("smudged", "parcelId").suggestion, "14-032-019");
  assert.match(field("seller", "grantor").notes.join(" "), /Linda M\. Carver/);
  assert.equal(read("partial").flags.length, 1);
  assert.equal(field("trust", "price").value, null);
  assert.match(field("trust", "grantor").notes.join(" "), /trustee/);
});

test("a model value that is not in the document is discarded", () => {
  const text = sample("trust");
  const r = check(text, readWithRules(text), { price: "$250,000" }, ROLL);
  const price = r.fields.find((f) => f.field === "price")!;
  assert.equal(price.value, null);
  assert.match(price.notes.join(" "), /not in the document/);
});

test("a model that disagrees with the rules lowers confidence", () => {
  const text = sample("clean");
  const r = check(text, readWithRules(text), { grantee: "MARIA L. ORTEGA" }, ROLL);
  assert.equal(r.status, "review");
});

test("approval needs every unclear field corrected or confirmed", async () => {
  const office = new Office(noModel);
  const t = await office.read("smudged", sample("smudged"), false, "t");
  assert.throws(() => office.decide(t.id, "approve", {}, [], ""), /Parcel number/);
  assert.throws(() => office.decide(t.id, "approve", {}, ["parcelId"], ""), /Did you mean 14-032-019/);
  assert.equal(office.roll.find((p) => p.parcelId === "14-032-019")!.owner, "Samuel T. Boyd");
  office.decide(t.id, "approve", { parcelId: "14-032-019" }, [], "");
  assert.equal(office.roll.find((p) => p.parcelId === "14-032-019")!.owner, "HANNAH R. KIM");
});

test("a partial interest keeps the existing owner on the roll", async () => {
  const office = new Office(noModel);
  const t = await office.read("partial", sample("partial"), false, "t");
  office.decide(t.id, "approve", {}, ["price"], "");
  assert.match(office.roll.find((p) => p.parcelId === "22-004-031")!.owner, /James R\. Okafor and ADA N\. OKAFOR/);
});

test("the API reads, reports a missing model honestly and refuses a double decision", async () => {
  const app = await buildApp(noModel);
  const res = await app.inject({ method: "POST", url: "/api/read", payload: { sampleId: "clean", useModel: true } });
  const t = res.json().transfer;
  assert.match(t.reader, /rules only/);
  const url = `/api/transfers/${t.id}/decide`;
  assert.equal((await app.inject({ method: "POST", url, payload: { action: "approve" } })).statusCode, 200);
  assert.equal((await app.inject({ method: "POST", url, payload: { action: "approve" } })).statusCode, 409);
  await app.close();
});
