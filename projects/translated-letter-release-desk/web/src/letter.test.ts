import { describe, expect, it } from "vitest";
import { checkLetter, fill, findFacts, maskLetter } from "./letter";
import { phraseDraft } from "./phrases";
import { LETTERS } from "./sample";

const status = (en: string, tr: string, lang = "Spanish") => checkLetter(en, tr, lang).rows.map((r) => [r.kind, r.status]);
const values = (t: string, lang = "Spanish") => findFacts(t, lang).map((f) => `${f.kind}:${f.values.join("|")}`);

describe("reading facts", () => {
  it("reads the English letter month first", () => {
    expect(findFacts("Come on 03/04/2027 at 9:30 AM, call (555) 555-0134 or pay $1,250.00 (5%). Case SN-448210.", null).map((f) => f.values[0]))
      .toEqual(["2027-03-04", "570", "5555550134", "125000", "5", "SN448210"]);
  });
  it.each([
    ["el 4 de marzo de 2027", "Spanish"], ["ngày 4 tháng 3 năm 2027", "Vietnamese"], ["2027年3月4日", "Chinese"], ["4 mas 2027", "Haitian Creole"],
  ])("%s", (t, lang) => expect(values(t, lang)).toEqual(["date:2027-03-04"]));
  it.each([
    ["a las 9:30 a. m.", "Spanish", 570], ["a las 2:15 de la tarde", "Spanish", 855], ["9 giờ 30 sáng", "Vietnamese", 570], ["下午2点15分", "Chinese", 855],
    ["12:00 PM", "Spanish", 720], ["12:30 a.m.", "Spanish", 30], ["中午12点", "Chinese", 720], ["下午2点半", "Chinese", 870],
  ])("%s", (t, lang, v) => expect(values(t, lang)).toEqual([`time:${v}`]));
  it.each([["$1,250.00", 125000], ["$1.250,00", 125000], ["1250 dólares", 125000], ["$291", 29100]])("%s", (t, v) => expect(values(t)).toEqual([`money:${v}`]));
});

describe("comparing a translation with the English letter", () => {
  it("accepts the same facts written the way the language writes them", () => {
    const r = checkLetter("Come on 03/04/2027 at 9:30 AM.", "Venga el 4 de marzo de 2027 a las 9:30 a. m.", "Spanish");
    expect(r.rows.map((x) => x.status)).toEqual(["ok", "ok"]);
    expect(r.verdict).toBe("match");
  });
  it("catches day and month swapped", () => {
    const r = checkLetter("Come on 03/04/2027.", "Venga el 3 de abril de 2027.", "Spanish");
    expect(r.rows[0]).toMatchObject({ status: "bad", kind: "date" });
    expect(r.rows[0].note).toContain("April 3, 2027");
    expect(r.verdict).toBe("block");
  });
  it("digits copied as they are can be read the other way round", () => {
    expect(status("By 03/04/2027.", "Antes del 03/04/2027.")).toEqual([["date", "look"]]);
    expect(status("By 03/24/2027.", "Antes del 03/24/2027.")).toEqual([["date", "ok"]]);
    expect(status("By 03/03/2027.", "Antes del 03/03/2027.")).toEqual([["date", "ok"]]);
  });
  it("catches a missing deadline, a wrong amount, night for morning, and a fact that was made up", () => {
    expect(status("Ask by 03/30/2027.", "Pida pronto.")).toEqual([["date", "bad"]]);
    expect(status("You get $291.00.", "Usted recibe $219.00.")).toEqual([["money", "bad"]]);
    expect(status("At 9:30 AM.", "A las 9:30 de la noche.")).toEqual([["time", "bad"]]);
    expect(status("Call us.", "Llame al (555) 555-0199.")).toEqual([["phone", "bad"]]);
  });
  it("sees two dates that changed places between lines, and within a line", () => {
    const en = "Benefits stop on 02/28/2027.\nAsk by 03/30/2027.";
    expect(status(en, "Los beneficios terminan el 30 de marzo de 2027.\nPida antes del 28 de febrero de 2027.").map((x) => x[1])).toEqual(["bad", "bad"]);
    expect(status("From 02/01/2027 to 02/28/2027.", "Desde el 28 de febrero de 2027 hasta el 1 de febrero de 2027.").map((x) => x[1])).toEqual(["look", "look"]);
  });
  it("a date without its year, and a time without morning or afternoon, need a look", () => {
    expect(status("On 03/14/2027.", "El 14 de marzo.")).toEqual([["date", "look"]]);
    expect(status("At 9:30 AM.", "A las 9:30.")).toEqual([["time", "look"]]);
  });
  it("names a date that does not exist in the English letter", () => {
    const r = checkLetter("By 02/30/2027.", "Antes del 30 de febrero de 2027.", "Spanish");
    expect(r.rows[0].status).toBe("bad");
    expect(r.rows[0].note).toContain("English");
  });
  it("wants the required term", () => {
    expect(status("You have the right to a fair hearing.", "Tiene derecho a una audiencia imparcial.")).toEqual([["term", "ok"]]);
    expect(status("You have the right to a fair hearing.", "Tiene derecho a una feria.")).toEqual([["term", "bad"]]);
  });
  it("blocks a sentence left in English, a lost line and the wrong script", () => {
    expect(checkLetter("Please bring proof of income.", "Please bring proof of income.", "Spanish").verdict).toBe("block");
    expect(checkLetter("One line here.\nAnother line here.", "Una línea aquí.", "Spanish").verdict).toBe("look");
    expect(checkLetter("Bring proof.", "Traiga prueba.", "Chinese").verdict).toBe("block");
  });
  it("never passes a deadline, a day or an hour written in words without a look", () => {
    expect(checkLetter("You have ten days to appeal.", "Tiene treinta días para apelar.", "Spanish")).toMatchObject({ verdict: "look", rows: [{ kind: "words", english: "ten" }] });
    expect(status("Come on Monday, 03/01/2027.", "Venga el martes 1 de marzo de 2027.")).toEqual([["date", "ok"], ["words", "look"]]);
    expect(checkLetter("We close at noon. Reply within one week.", "Cerramos a medianoche. Responda en un mes.", "Spanish").rows.map((r) => r.english)).toEqual(["noon", "one week"]);
    expect(checkLetter("This one is for you.", "Este es para usted.", "Spanish").rows).toEqual([]);
  });
  it("says when a language is not known to it", () => {
    expect(checkLetter("By 03/14/2027.", "x", "Arabic").rows.some((r) => r.kind === "language")).toBe(true);
  });
  it("an unreadable or huge text does not hang", () => {
    const t = Date.now();
    checkLetter("9".repeat(20000), "1/".repeat(10000) + " de ".repeat(5000), "Spanish");
    expect(Date.now() - t).toBeLessThan(3000);
  });
});

describe("drafts", () => {
  it("hides every fact from the model and puts it back in the form of the language", () => {
    const m = maskLetter("Come on 03/04/2027 at 9:30 AM.\nCase SN-448210.");
    expect(m.text).toBe("Come on {f1} at {f2}.\nCase {f3}.");
    expect(fill("Venga el {f1} a las {f2}.\nCaso {f3}.", m.facts, "Spanish")).toBe("Venga el 4 de marzo de 2027 a las 9:30 a. m.\nCaso SN-448210.");
  });
  it.each(["Spanish", "Vietnamese", "Chinese"])("the stored sentences pass the check in %s", (lang) => {
    for (const l of LETTERS) {
      const d = phraseDraft(l.english, lang);
      expect(d.untranslated).toBe(0);
      expect(checkLetter(l.english, d.text, lang).rows.filter((r) => r.status !== "ok")).toEqual([]);
    }
  });
  it("an unknown sentence stays in English, is counted, and is blocked", () => {
    const d = phraseDraft("Please bring your cat to the office.", "Spanish");
    expect(d.untranslated).toBe(1);
    expect(checkLetter("Please bring your cat to the office.", d.text, "Spanish").verdict).toBe("block");
  });
  it("the sample draft with mistakes is blocked for the date", () => {
    const l = LETTERS[0];
    const bad = checkLetter(l.english, l.faulty, "Spanish").rows.filter((r) => r.status === "bad");
    expect(bad.map((r) => r.kind)).toEqual(["date", "phone"]);
  });
});
