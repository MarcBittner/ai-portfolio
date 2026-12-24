import { execFile } from "node:child_process";
import fs from "node:fs";
import type { AddressInfo } from "node:net";
import os from "node:os";
import path from "node:path";
import { promisify } from "node:util";
import { afterAll, beforeAll, expect, test } from "vitest";
import { defaults } from "../src/core/job.ts";
import { supervise } from "../src/supervise.ts";
import type { Result } from "../src/core/types.ts";
import { openNodeWorker } from "../src/node-worker.ts";
import { createServer } from "../server.ts";
import { sample } from "./helpers.ts";

const run = promisify(execFile);
const folder = fs.mkdtempSync(path.join(os.tmpdir(), "takeover-"));
afterAll(() => fs.rmSync(folder, { recursive: true, force: true }));

/** Exit codes other than 0 are answers here, not accidents. */
const node = (args: string[], cwd = process.cwd()) =>
  run(process.execPath, args, { cwd, maxBuffer: 1e8 }).then((r) => ({ ...r, code: 0 }), (e: { stdout: string; stderr: string; code: number }) => e);

/** Two runs differ only in how long they took and when their rows were made. */
const timeless = (result: Result): Result => {
  const text = JSON.stringify({ ...result, stages: result.stages.map((stage) => ({ ...stage, ms: 0 })) });
  return JSON.parse(text.replace(/\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d+\+00/g, "now")) as Result;
};

test("the command gives the same result object as the worker behind the page", async () => {
  const [command, page] = await Promise.all([
    node(["cli.mjs", "sample/grooming-app", "--json", "--out", folder]),
    supervise(openNodeWorker, { app: "grooming-app", files: sample(), options: defaults() }),
  ]);
  expect(command.code).toBe(1);
  expect(timeless(JSON.parse(command.stdout) as Result)).toEqual(timeless(page));
  expect(fs.readFileSync(path.join(folder, "risk-note.md"), "utf8")).toContain("in 6 places");
});

test("the downloaded test fails on the sample and passes on the fixed sample", async () => {
  const outcome = async (name: string, ...sources: string[]) => {
    const app = path.join(folder, name);
    for (const source of sources) fs.cpSync(source, app, { recursive: true });
    fs.copyFileSync(path.join(folder, "tenant-isolation.test.mjs"), path.join(app, "tenant-isolation.test.mjs"));
    fs.symlinkSync(path.resolve("node_modules"), path.join(app, "node_modules"));
    const { stdout, code } = await node(["--test", "--test-reporter=tap", "tenant-isolation.test.mjs"], app);
    return { code, failed: [...stdout.matchAll(/^\s*not ok \d+ - (.+)$/gm)].map((m) => m[1]!) };
  };
  const [broken, fixed] = await Promise.all([outcome("app", "sample/grooming-app"), outcome("fixed", "sample/grooming-app", "sample/grooming-app-fixed")]);
  expect(fixed).toEqual({ code: 0, failed: [] });
  expect(broken.code).toBe(1);
  for (const name of ["table pet_photos: member read", "table customers: member read", "view invoice_totals: member read", "table reminders: member add", "function search_customers: member read", "query in app/api/invoices/[id]/route.ts"]) {
    expect(broken.failed.some((line) => line.startsWith(name)), name).toBe(true);
  }
  expect(broken.failed.some((line) => line.startsWith("table invoices"))).toBe(false);
});

let base = "";
const site = path.join(folder, "site");
fs.mkdirSync(site);
fs.writeFileSync(path.join(site, "index.html"), "<h1>hello</h1>");
const server = createServer(site);
beforeAll(async () => { await new Promise<void>((ready) => { server.listen(0, ready); }); base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`; });
afterAll(() => { server.close(); });

test("the server forbids connections to other hosts on every answer", async () => {
  for (const url of ["/", "/health", "/nothing"]) {
    const policy = (await fetch(base + url)).headers.get("content-security-policy");
    expect(policy).toContain("connect-src 'self'");
    expect(policy).toContain("default-src 'none'");
    expect(policy).not.toMatch(/https?:|\*/);
  }
  expect((await fetch(`${base}/health`)).status).toBe(200);
  expect(await (await fetch(base)).text()).toContain("hello");
  expect((await fetch(`${base}/..%2f..%2fpackage.json`)).status).toBe(404);
});

test("the page tells proxies not to add scripts of their own", async () => {
  expect((await fetch(base)).headers.get("cache-control")).toBe("no-cache, no-transform");
});

test("no route accepts an upload", async () => {
  for (const method of ["POST", "PUT", "PATCH", "DELETE"]) {
    for (const url of ["/", "/health", "/upload", "/index.html"]) {
      expect((await fetch(base + url, { method, body: method === "DELETE" ? undefined : "create table t (id int)" })).status).toBe(405);
    }
  }
});
