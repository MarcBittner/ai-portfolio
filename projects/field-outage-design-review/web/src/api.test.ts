import { afterEach, expect, it, vi } from "vitest";
import { ApiError, call } from "./api";

afterEach(() => vi.unstubAllGlobals());

const silent = (_: string, init: RequestInit) =>
  new Promise((_ok, fail) => init.signal!.addEventListener("abort", () => fail(new Error("aborted"))));

it("gives up on a server that never answers", async () => {
  vi.stubGlobal("fetch", silent);
  const error = await call("/api/plan", {}, undefined, 20).catch((e) => e as ApiError) as ApiError;
  expect(error).toBeInstanceOf(ApiError);
  expect(error.problem.error).toContain("does not answer");
});

it("passes a cancelled call on without a message for the visitor", async () => {
  vi.stubGlobal("fetch", silent);
  const abort = new AbortController();
  const reply = call("/api/plan", {}, abort.signal).catch((e) => e);
  abort.abort();
  expect(await reply).not.toBeInstanceOf(ApiError);
});
