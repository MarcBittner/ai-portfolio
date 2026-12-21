import assert from "node:assert/strict";
import { test } from "node:test";
import { authorize, receiveBilling, schedulePost, signBilling, signToken, tick, verifyToken, listPosts, Denied } from "../src/core.ts";
import { notifications, openStore, posts, channelPublished } from "../src/db.ts";
import { eq } from "drizzle-orm";

const ana = { userId: "ana", client: "web" };
const ben = { userId: "ben", client: "web" };
const cleo = { userId: "cleo", client: "mobile" };
const dev = { userId: "dev", client: "web" };
const post = (store: Awaited<ReturnType<typeof openStore>>, who = ben, body = "hello", channel = "instagram", inMinutes = 0) =>
  schedulePost(store.db, who, { workspaceId: "fern", channel, body, inMinutes });
const code = (p: Promise<unknown>) => p.then(() => "ok", (e) => (e instanceof Denied ? e.code : String(e)));
const event = (id: string, type: string, created: number, data: object) => JSON.stringify({ id, type, created, data: { workspace: "fern", ...data } });
const bill = (s: Awaited<ReturnType<typeof openStore>>, raw: string) => receiveBilling(s, raw, signBilling(raw));

test("a tampered or expired token yields no user", () => {
  const t = signToken("ana");
  assert.equal(verifyToken(t), "ana");
  assert.equal(verifyToken(t.replace(/.$/, (c) => (c === "0" ? "1" : "0"))), null);
  assert.equal(verifyToken(signToken("ana", -1)), null);
  assert.equal(verifyToken(undefined), null);
});

test("roles gate actions and a non-member sees nothing of another workspace", async () => {
  const s = await openStore();
  assert.equal(await code(post(s, cleo)), "ROLE_TOO_LOW");
  assert.equal(await code(post(s, dev)), "NOT_MEMBER");
  assert.equal(await code(listPosts(s.db, dev, "fern")), "NOT_MEMBER");
  assert.equal(await code(listPosts(s.db, cleo, "fern")), "ok");
  assert.equal((await authorize(s.db, { userId: null, client: "web" }, "fern", "post.view")).ok, false);
  assert.equal(await code(post(s, ben)), "ok");
});

test("free plan blocks the 4th scheduled post and tiktok; a verified upgrade lifts both", async () => {
  const s = await openStore();
  assert.equal(await code(post(s, ben, "x", "tiktok")), "CHANNEL_NOT_ON_PLAN");
  for (let i = 0; i < 3; i++) await post(s);
  assert.equal(await code(post(s)), "PLAN_LIMIT");
  assert.equal((await bill(s, event("e1", "customer.subscription.updated", 10, { plan: "pro" }))).result, "plan set to pro");
  assert.equal(await code(post(s, ben, "x", "tiktok")), "ok");
});

test("billing webhook: bad signature, replayed event and stale event change nothing", async () => {
  const s = await openStore();
  const up = event("e1", "customer.subscription.updated", 10, { plan: "pro" });
  assert.equal((await receiveBilling(s, up, "00")).status, 400);
  await bill(s, up);
  assert.equal((await bill(s, up)).result, "duplicate event ignored");
  assert.equal((await bill(s, event("e0", "customer.subscription.updated", 5, { plan: "free" }))).result, "stale event ignored");
  assert.equal((await bill(s, event("e2", "customer.subscription.updated", 20, { plan: "free" }))).result, "plan set to free");
  const mine = await s.db.select().from(notifications).where(eq(notifications.userId, "ana"));
  assert.equal(mine.filter((n) => n.kind === "billing.plan" && n.via === "in-app").length, 2);
});

test("two payment_failed events for one invoice notify the owner once", async () => {
  const s = await openStore();
  await bill(s, event("p1", "invoice.payment_failed", 1, { invoice: "in_9" }));
  assert.equal((await bill(s, event("p2", "invoice.payment_failed", 2, { invoice: "in_9" }))).result, "owners already notified for this invoice");
  const rows = await s.db.select().from(notifications).where(eq(notifications.kind, "billing.payment_failed"));
  assert.equal(rows.filter((n) => n.via === "in-app").length, 1);
});

test("the worker publishes a due post once and respects a muted email channel", async () => {
  const s = await openStore();
  await post(s, ben, "hi", "instagram", 5);
  assert.equal((await tick(s, 4)).published, 0);
  assert.equal((await tick(s, 1)).published, 1);
  const n = await s.db.select().from(notifications).where(eq(notifications.userId, "ben"));
  assert.deepEqual(n.map((x) => x.via).sort(), ["email", "in-app"]);
  const second = await post(s, ben, "hi", "instagram", 0);
  await s.db.update(posts).set({ authorId: "cleo" }).where(eq(posts.id, second.id));
  await tick(s, 1);
  const c = await s.db.select().from(notifications).where(eq(notifications.userId, "cleo"));
  assert.deepEqual(c.map((x) => x.via), ["in-app"]);
});

test("a lost reply is retried with the same idempotency key and the channel sees one post", async () => {
  const s = await openStore();
  await post(s, ben, "[lose-reply]");
  await tick(s, 0);
  assert.equal((await s.db.select().from(posts))[0].status, "scheduled");
  await tick(s, 2);
  assert.equal((await s.db.select().from(posts))[0].status, "published");
  assert.equal((await s.db.select().from(channelPublished)).length, 1);
});

test("a worker that dies mid-publish is recovered after the lease expires", async () => {
  const s = await openStore();
  await post(s, ben, "[crash]");
  assert.equal((await tick(s, 0)).crashed, 1);
  assert.equal((await tick(s, 4)).published, 0);
  assert.equal((await tick(s, 1)).published, 1);
});

test("retries back off, then a dead post notifies author and owner once; a rejected post fails at once", async () => {
  const s = await openStore();
  await post(s, ben, "[down]");
  let failed = 0;
  for (let i = 0; i < 6; i++) failed += (await tick(s, 8)).failed;
  assert.equal(failed, 1);
  const p = (await s.db.select().from(posts))[0];
  assert.equal(p.status, "failed");
  assert.equal(p.attempts, 4);
  const rows = (await s.db.select().from(notifications)).filter((n) => n.kind === "post.failed" && n.via === "in-app");
  assert.deepEqual(rows.map((r) => r.userId).sort(), ["ana", "ben"]);
  await post(s, ben, "[reject]");
  assert.equal((await tick(s, 0)).failed, 1);
});
