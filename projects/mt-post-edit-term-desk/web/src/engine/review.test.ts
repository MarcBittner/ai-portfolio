// @vitest-environment jsdom
import { describe, expect, it } from "vitest";
import { answer, batchOf, confirmClean, questions, sampleDesk, write } from "../desk";
import { newLines, ruleEdit, type Batch } from "./check";
import { readFile } from "./files";
import { numberFaults } from "./numbers";
import type { Locale } from "./types";

const blocked = (s: string, t: string, l: Locale = "de-DE") => numberFaults(s, t, l).filter((x) => x.missing).map((x) => x.message);

describe("version numbers are names, not decimals", () => {
  it.each([
    ["We compared GPT-4 with Llama 3.1.", "Wir haben GPT-4 mit Llama 3.1 verglichen."],
    ["The server still accepts TLS 1.2.", "Der Server akzeptiert noch TLS 1.2."],
    ["Update to version 2.5.1 today.", "Aktualisieren Sie heute auf Version 2.5.1."],
    ["Python 3.11 is needed.", "Python 3.11 wird benötigt."],
  ])("%s", (s, t) => expect(blocked(s, t)).toEqual([]));
  it("a changed version is found, and the edit keeps the point", () => {
    const b: Batch = { locale: "de-DE", entries: [], decisions: {}, lines: newLines([["The server accepts TLS 1.3.", "Der Server akzeptiert TLS 1.2."]]) };
    expect(ruleEdit(b, 0).text).toBe("Der Server akzeptiert TLS 1.3.");
  });
  it("a real decimal still needs a comma, also after a capital at the start", () => {
    expect(blocked("Accuracy rose by 3.5 points.", "Die Genauigkeit stieg um 3.5 Punkte.")).toHaveLength(1);
    expect(blocked("Only 3.5 hours were lost.", "Nur 3.5 Stunden gingen verloren.")).toHaveLength(1);
    expect(blocked("Only 3.5 hours were lost.", "Nur 3,5 Stunden gingen verloren.")).toEqual([]);
  });
});

describe("short scale words", () => {
  it.each<[string, string, Locale]>([
    ["It cost $4.5 million.", "Es kostete 4,5 Mio. $.", "de-DE"], ["It cost $4.5 billion.", "Es kostete 4,5 Mrd. $.", "de-DE"],
    ["It cost $4.5 million.", "Cela a coûté 4,5\u00a0M$.", "fr-FR"], ["It cost €4.5 billion.", "Cela a coûté 4,5 Md€.", "fr-FR"],
    ["It cost €4.5 million.", "Costó 4,5 M€.", "es-ES"], ["It cost €4.5 billion.", "È costato 4,5 mld €.", "it-IT"],
    ["The loss was $1.2M.", "Der Verlust betrug 1,2 Mio. $.", "de-DE"],
  ])("%s | %s", (s, t, l) => expect(blocked(s, t, l)).toEqual([]));
  it("Mrd. for a million is still an error", () => {
    expect(blocked("It cost $4.5 million.", "Es kostete 4,5 Mrd. $.")[0]).toContain("1,000 times too much");
    expect(blocked("The loss was $1.2M.", "Der Verlust betrug 1,2 Mrd. $.")).toHaveLength(1);
  });
  it("an odd source number does not become zero", () => expect(blocked("3,5 billion tokens", "3 Token").join()).not.toContain(" 0 "));
});

describe("the region of a file", () => {
  const file = (lang: string) => readFile("a.xlf", `<xliff version="1.2"><file target-language="${lang}"><body><trans-unit id="1"><source>a b</source><target>c</target></trans-unit></body></file></xliff>`);
  it("another region or language is refused by name, a bare language is taken", () => {
    expect(file("es-MX").error).toContain("es-MX");
    expect(file("pt-BR").error).toContain("pt-BR");
    expect([file("es").locale, file("ES-es").locale, file("de_DE").locale, file("").locale]).toEqual(["es-ES", "es-ES", "de-DE", null]);
  });
});

it("a line that has the new word already is not reported as another term", () => {
  let d = write(sampleDesk("de-DE"), 3, "Die KI-Sicherheitsevaluierungen liefen vor jedem Release Candidate.");
  const q = questions(d)[0];
  d = answer(confirmClean(d), q, q.entryIds[0], { base: "KI-Sicherheit", gender: "f" });
  expect(d.asked[0].report).toMatchObject({ falseHits: [10, 13, 14, 17], rightHits: [3] });
  expect(batchOf(d).lines[2].reopened).toBe("");
});
