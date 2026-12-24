import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { fault, told, writeCopy } from "../src/server/copy";
import { Desk } from "../src/server/engine";
import { app } from "../src/server/http";
import { readBrief, SAMPLES } from "../src/shared/brief";

const ID = "33333333-3333-4333-8333-333333333333";
let desk: Desk;
let web: ReturnType<typeof app>;
const post = async (path: string, body: unknown = {}) => {
  const r = await web.request(`/api/${path}`, { method: "POST", body: JSON.stringify(body), headers: { "x-desk": ID } });
  return { status: r.status, d: (await r.json()) as any };
};
const send = (slug: string, fields: Record<string, string>) =>
  web.request(`/p/${slug}`, { method: "POST", body: new URLSearchParams(fields), headers: { "content-type": "application/x-www-form-urlencoded" } });
const good = { key: "abcdefgh-1", name: "Robin Vale", email: "robin@example.com", card: "works" };

beforeEach(() => {
  desk = new Desk(":memory:");
  web = app(desk);
});
afterEach(() => vi.unstubAllEnvs());

async function live(): Promise<string> {
  await post("decide", { units: 100, charge: "now", phone: "no" });
  return (await post("live")).d.idea.slug;
}

test("the draft is not public, the live page is, and it runs no script", async () => {
  const slug = (await post("brief", { brief: SAMPLES[0]!.text })).d.idea.slug;
  expect((await web.request(`/p/${slug}`)).status).toBe(404);
  await live();
  const r = await web.request(`/p/${slug}`);
  const html = await r.text();
  expect(r.status).toBe(200);
  expect(html).toContain("Pre-order for $38");
  expect(html).not.toMatch(/<script|https?:\/\//);
  expect(r.headers.get("content-security-policy")).toContain("default-src 'none'");
});

test("notes to the engineer never reach the page", async () => {
  await post("brief", { brief: SAMPLES[0]!.text });
  const slug = await live();
  const html = await (await web.request(`/p/${slug}`)).text();
  expect(html).not.toMatch(/tonight|phone numbers/i);
});

test("a brief with code in it is shown as text", async () => {
  await post("brief", { brief: "<script>alert(1)</script> lamp. $5. Only 5. Ships in May." });
  const slug = await live();
  const html = await (await web.request(`/p/${slug}`)).text();
  expect(html).not.toContain("<script>");
  expect(html).toContain("&lt;script&gt;");
});

test("ordering on the page answers with a page of its own", async () => {
  const slug = await live();
  const r = await send(slug, good);
  expect([r.status, r.headers.get("location")]).toEqual([303, `/p/${slug}/done`]);
  expect(await (await web.request(`/p/${slug}/done`)).text()).toContain("You are in");
  expect((await send(slug, { ...good, key: "abcdefgh-2", card: "declined" })).headers.get("location")).toBe(`/p/${slug}/declined`);
});

test("a wrong email keeps what was typed and orders nothing", async () => {
  const slug = await live();
  const r = await send(slug, { ...good, email: "robin@", name: "Robin <b>" });
  const html = await r.text();
  expect(r.status).toBe(422);
  expect(r.headers.get("cache-control")).toBe("private, no-cache");
  expect(html).toContain("does not look right");
  expect(html).toContain('value="Robin &lt;b&gt;"');
  expect(html).toContain('value="abcdefgh-1"');
  expect(desk.state(ID).orders).toHaveLength(0);
});

test("the closed page says so and takes no order", async () => {
  const slug = await live();
  await post("drop", { note: "We changed our minds." });
  expect(await (await web.request(`/p/${slug}`)).text()).toContain("We changed our minds.");
  expect((await send(slug, good)).headers.get("location")).toBe(`/p/${slug}/closed`);
});

test.each([
  ["live", {}, 409], ["decide", { units: 0 }, 422], ["decide", { units: "x" }, 422], ["decide", { ship: "2027-13" }, 422],
  ["decide", { admin: true }, 422], ["brief", { brief: "x".repeat(1501) }, 422], ["look", { look: "neon" }, 422],
  ["drop", { note: "" }, 409], ["next", {}, 409], ["buyers", {}, 409], ["brief", { brief: "x".repeat(30000) }, 413],
])("%s refuses %j", async (path, body, status) => {
  const r = await post(path, body);
  expect(r.status).toBe(status);
  expect(r.d.detail).toMatch(/\.$/);
});

test("no desk id, no desk", async () => {
  expect((await web.request("/api/desk")).status).toBe(409);
});

test("the live page stays under 100 KB with its fonts", async () => {
  const d = (await post("brief", { brief: SAMPLES[0]!.text })).d;
  expect(d.page.files).toBe(4);
  expect(d.page.bytes).toBeLessThan(100_000);
});

test("the model is told the public facts only", () => {
  expect(told(readBrief(SAMPLES[0]!.text, new Date("2026-12-24")))).not.toMatch(/phone|tonight|episode/);
});

const src = "A card deck for hard conversations.\n60 questions.\nPrice $38.";
const c = { headline: "Say the hard thing", lead: "A deck of 60 questions.", points: [] as string[] };
test("copy with a made-up number, claim or link is thrown out", () => {
  expect(fault(c, src)).toBe("");
  expect(fault({ ...c, lead: "Loved by 10,000 couples with this deck." }, src)).toContain("10000");
  expect(fault({ ...c, points: ["Proven to help."] }, src)).toContain("Proven");
  expect(fault({ ...c, points: ["See www.x.com"] }, src)).toContain("address");
  expect(fault({ ...c, headline: "Shoes", lead: "Run in them." }, src)).toContain("not about");
  expect(fault({ ...c, headline: "x".repeat(90) }, src)).toContain("fit");
});

test("with a dead model, or none, the page uses the brief's own words and says so", async () => {
  const f = readBrief(SAMPLES[0]!.text, new Date());
  expect((await writeCopy(f)).note).toContain("No model");
  vi.stubEnv("LLM_GATEWAY_URL", "http://127.0.0.1:1");
  expect(await writeCopy(f)).toMatchObject({ source: "brief", headline: "A card deck for hard conversations", note: expect.stringContaining("did not answer") });
  expect((await writeCopy(f, async () => ({ text: "sorry", label: "m" }))).source).toBe("brief");
  expect((await writeCopy(f, async () => ({ text: JSON.stringify(c), label: "m" }))).source).toBe("model");
});

test("a number in words, a new date or a free offer is thrown out as well", () => {
  expect(fault({ ...c, lead: "Loved by ten thousand couples, this deck." }, src)).toContain("ten");
  expect(fault({ ...c, lead: "Sixty questions in a deck." }, src)).toBe("");
  expect(fault({ ...c, lead: "The deck ships in April." }, src)).toContain("April");
  expect(fault({ ...c, points: ["Free shipping."] }, src)).toContain("Free");
});

test("the thank-you page is true while the CRM is down, and the notice names what each system gets", async () => {
  await post("brief", { brief: SAMPLES[0]!.text });
  await post("decide", { units: 9, charge: "now", phone: "optional" });
  const slug = (await post("live")).d.idea.slug;
  await post("switch", { system: "crm", down: true });
  const to = (await send(slug, good)).headers.get("location")!;
  expect(await (await web.request(to)).text()).not.toContain("has reached");
  const html = await (await web.request(`/p/${slug}`)).text();
  expect(html).toContain("The card processor gets your name and email, and keeps its own records.");
  expect(html).toContain("Only the customer list gets your phone number.");
});

test("the page travels compressed, as its size on the desk says", async () => {
  const slug = await live();
  for (const path of [`/p/${slug}`, "/page/page.css"])
    expect((await web.request(path, { headers: { "accept-encoding": "gzip" } })).headers.get("content-encoding")).toBe("gzip");
});
