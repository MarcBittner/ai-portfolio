import { expect, test } from "vitest";
import type { Cell, Reply } from "./api";
import { alternates, headline, language, role, short, toll } from "./words";

const reply = (now: Partial<Reply["now"]>) => ({ versions: 22, searches: 2000, now: { search: 0, answers: 0, untidy: 0, bad: 0, ...now } }) as Reply;

test("the headline follows the worst fault left", () => {
  expect(headline(reply({ bad: 16, untidy: 5 }))).toBe("16 of 22 lesson versions are hard to find");
  expect(headline(reply({ untidy: 5 }))).toContain("5 of 22 versions have loose ends");
  expect(headline(reply({}))).toContain("Each of the 22");
  expect(headline({ ...reply({ bad: 15 }), differ: 41 })).toBe("This release would leave 15 of 22 lesson versions hard to find");
});

test("search engines and answer engines are told apart", () => {
  expect(toll(reply({ bad: 2, answers: 600 }))).toContain("many AI crawlers find no text");
  expect(toll(reply({ bad: 2, answers: 600, search: 500 }))).toContain("At risk in search engines: 500. At risk in AI answers: all 600");
  expect(toll(reply({ bad: 2, answers: 600, search: 600 }))).toContain("hit alike");
});

test("a crawl without search numbers is not called safe", () => {
  expect(toll({ ...reply({ bad: 2 }), searches: 0 })).toContain("no search numbers");
});

test("an untranslated page is named with its share", () => {
  const c = { role: "untranslated", lang: "pt", own: 0.434, main: "https://a.example/x/y" } as Cell;
  expect(role(c)).toBe("This page says it is in Portuguese, but only 43% of its text is. The plan treats it as a copy of /x/y.");
});

test("odd values do not break the page", () => {
  expect(language("not a tag!")).toBe("not a tag!");
  expect(short("")).toBe("none");
  expect(alternates({ canonical: "", hreflang: null, sitemap: false })).toEqual(["none"]);
});
