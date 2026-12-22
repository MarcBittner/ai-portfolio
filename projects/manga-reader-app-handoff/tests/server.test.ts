import { afterAll, beforeAll, expect, it } from "vitest";
import { makeServer } from "../server/app.mjs";
import { checkChapter } from "../src/core/contract";

const server = makeServer();
let base = "";
beforeAll(() => new Promise<void>((done) => server.listen(0, () => { base = `http://127.0.0.1:${server.address().port}`; done(); })));
afterAll(() => void server.close());
const get = (path: string) => fetch(base + path);

it("answers health", async () => expect((await get("/health")).status).toBe(200));
it("serves each partner behaviour", async () => {
  const body = async (mode: string) => checkChapter(await (await get(`/api/partner/chapter?mode=${mode}`)).json());
  expect((await body("healthy")).ok).toBe(true);
  expect((await body("changed")).ok).toBe(false);
  expect((await get("/api/partner/chapter?mode=error")).status).toBe(503);
});
it("does not serve files outside the build", async () => expect((await get("/..%2fpackage.json")).status).toBe(404));
