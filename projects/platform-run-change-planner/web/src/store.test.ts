import { expect, it } from "vitest";
import { fresh, load, save } from "./store";

const box = (text: string | null = null) => {
  const b = { text, getItem: () => b.text, setItem: (_: string, v: string) => { b.text = v; } };
  return b;
};

it("gives back what it kept", () => {
  const b = box();
  const s = { ...fresh(), sorted: true, option: "none" };
  s.set.cap = 26400;
  expect(save(b, s)).toBe(true);
  expect(load(b)).toEqual(s);
});

it.each([null, "", "{", "[]", '{"set":5}', '{"own":true,"texts":{"people":"x","work":"","log":""}}', '{"set":{"cap":null}}', '{"signed":{}}'])(
  "starts with the sample when it finds %s", (text) => expect(load(box(text))).toEqual(fresh()));

it("goes on without a store that works", () => {
  expect(load(undefined)).toEqual(fresh());
  expect(save({ setItem: () => { throw new Error("full"); } }, fresh())).toBe(false);
});
