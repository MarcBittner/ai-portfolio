import { expect, it } from "vitest";
import { fresh, load, save } from "./store";

const memory = () => { let v: string | null = null; return { getItem: () => v, setItem: (_: string, x: string) => { v = x; } }; };

it("keeps the reader's calls on the sample, and never their own data's", () => {
  const m = memory(), s = fresh();
  s.read = { yours: { secret: { job: "date", by: "you", words: "" } }, bundle: { hello: { job: "news", by: "you", words: "" } } };
  save(m, s);
  expect(m.getItem()).not.toContain("secret");
  expect(load(m).read.bundle.hello.job).toBe("news");
});

it("starts fresh from a damaged or foreign copy", () => {
  for (const bad of ["{", "5", "[]", '{"rules":{}}', JSON.stringify({ ...fresh(), read: { a: { b: { job: "x" } } } })]) expect(load({ getItem: () => bad })).toEqual(fresh());
  expect(load({ getItem: () => { throw new Error("blocked"); } })).toEqual(fresh());
});
