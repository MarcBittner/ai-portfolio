import { request } from "node:http";
import { afterAll, beforeAll, expect, it } from "vitest";
import { serve } from "./serve";

let server: Awaited<ReturnType<typeof serve>>;
beforeAll(async () => { server = await serve(); });
afterAll(() => server.stop());

const raw = (path: string) =>
  new Promise<number>((done) => {
    const { hostname, port } = new URL(server.url);
    request({ hostname, port, path }, (r) => { r.resume(); done(r.statusCode!); }).end();
  });

it("answers health, both markets and nothing outside its folder", async () => {
  expect((await fetch(`${server.url}/health`)).status).toBe(200);
  for (const path of ["/", "/de/", "/de"]) expect((await fetch(server.url + path)).status).toBe(200);
  for (const path of ["/../server.py", "/%2e%2e/server.py", "//etc/passwd", "/server.py", "/assets/"]) {
    expect(await raw(path), path).toBe(404);
  }
});

it("sends text compressed", async () => {
  const page = await fetch(`${server.url}/`, { headers: { "Accept-Encoding": "gzip" } });
  expect(page.headers.get("content-encoding")).toBe("gzip");
});
