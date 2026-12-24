import { describe, expect, it } from "vitest";
import { GLOSSARY, MACHINE, SOURCE } from "../data/sample";
import { acceptModelEdit, checkLine, newLines, readSource, ruleEdit, type Batch } from "./check";
import { parseGlossary } from "./glossary";
import { swapWord } from "./grammar";
import { formatNumber, readNumbers } from "./numbers";
import { answerTerm, openQuestions } from "./ripple";
import type { Form, Locale } from "./types";

const LOCALES = Object.keys(MACHINE) as Locale[];
const sample = (locale: Locale): Batch => ({
  locale, entries: parseGlossary(GLOSSARY[locale]).entries, decisions: {},
  lines: newLines(SOURCE.map((source, i) => [source, MACHINE[locale][i]])),
});
const one = (locale: Locale, source: string, target: string, glossary = GLOSSARY[locale]): Batch => ({
  locale, entries: parseGlossary(glossary).entries, decisions: {}, lines: newLines([[source, target]]),
});
const blocking = (b: Batch, i = 0) => checkLine(b, i).filter((f) => f.blocking);
const entry = (b: Batch, term: string, meaning = "") => b.entries.find((e) => e.term === term && e.reading.includes(meaning))!;
/** Lines whose confirmed state the linguist reaches by taking the rule edit, or by picking a reading. */
const confirmAll = (b: Batch): Batch => {
  let next = b;
  const put = (i: number, part: object) => { next = { ...next, lines: next.lines.map((l, k) => (k === i ? { ...l, ...part } : l)) }; };
  b.lines.forEach((l, i) => {
    if (blocking(next, i).some((f) => f.kind === "reading")) put(i, { readings: { training: entry(next, "training", "model").id } });
    put(i, { target: ruleEdit(next, i).text, confirmed: true });
    expect(blocking(next, i).map((f) => f.message), `${b.locale} line ${l.id}`).toEqual([]);
  });
  return next;
};

describe("which meaning of a word is meant", () => {
  const read = (id: number) => readSource(sample("de-DE"), id - 1).find((o) => o.term === "training")!;
  it("reads training by the words around it", () => {
    expect(read(2).entry?.reading).toBe("teaching a model");
    expect(read(14).entry?.reading).toBe("teaching staff");
    expect(read(17).entry?.reading).toBe("teaching a model"); // "security" is here too, but run and data outweigh it
  });
  it("does not guess when the source itself is unclear", () => {
    expect(read(15).entry).toBeNull();
    expect(read(15).candidates).toHaveLength(2);
    const f = blocking(sample("de-DE"), 14);
    expect(f.map((x) => x.kind)).toEqual(["reading"]);
  });
  it("reads the longest term, so 'prompt injection' is not cut", () => {
    expect(readSource(sample("de-DE"), 8).map((o) => o.term)).toEqual(["prompt injection", "safety"]);
  });
});

describe("the planted mistakes, worked out by hand", () => {
  const wanted: Record<Locale, number[]> = {
    "de-DE": [2, 4, 9, 11, 14, 15, 16],
    "es-ES": [2, 4, 7, 9, 11, 14, 15],
    "fr-FR": [2, 4, 9, 11, 14, 15],
    "it-IT": [2, 4, 7, 9, 11, 14, 15],
    "ja-JP": [2, 4, 9, 11, 14, 15, 16],
    "ko-KR": [2, 4, 9, 11, 14, 15],
  };
  it.each(LOCALES)("%s: stops at exactly these lines and no other", (locale) => {
    const b = sample(locale);
    expect(b.lines.filter((_, i) => blocking(b, i).length).map((l) => l.id)).toEqual(wanted[locale]);
  });
  const edits: [Locale, number, string][] = [
    ["de-DE", 2, "Das Training des Modells dauerte 21 Tage und nutzte 1,5 Billionen Token."],
    ["de-DE", 4, "Die Feinabstimmung veränderte nur 4\u00a0% der Gewichte."],
    ["de-DE", 9, "Die Prompt Injection ist nach wie vor das größte Sicherheitsrisiko für Agenten, die Webseiten lesen."],
    ["de-DE", 11, "Der Anhang nutzte CVE-2031-20417 aus und schrieb eine Datei namens updater.dll."],
    ["de-DE", 14, "Alle Mitarbeitenden hatten ihre Sicherheitsschulung im Januar abgeschlossen."],
    ["de-DE", 16, "Die Sicherheit war nicht beeinträchtigt, aber die Modellinferenz war 3 Stunden außer Betrieb."],
    ["es-ES", 2, "El entrenamiento del modelo duró 21 días y utilizó 1,5 billones de tokens."],
    ["es-ES", 4, "El ajuste fino modificó solo el 4\u00a0% de los pesos."],
    ["es-ES", 7, "La inferencia funciona ahora a 12.000 tokens por segundo."],
    ["es-ES", 9, "La inyección de prompts sigue siendo el principal riesgo de seguridad para los agentes que leen páginas web."],
    ["es-ES", 14, "Todos los empleados habían completado su formación de seguridad en enero."],
    ["fr-FR", 2, "L'entraînement du modèle a duré 21 jours et a utilisé 1,5 billion de tokens."],
    ["fr-FR", 4, "L'affinage n'a modifié que 4\u202f% des poids."],
    ["fr-FR", 9, "L'injection de prompt reste le principal risque de sécurité pour les agents qui lisent des pages web."],
    ["fr-FR", 14, "Tous les employés avaient terminé leur formation à la sécurité en janvier."],
    ["it-IT", 4, "Il fine-tuning ha modificato solo il 4% dei pesi."],
    ["it-IT", 9, "La prompt injection resta il principale rischio di sicurezza per gli agenti che leggono pagine web."],
    ["it-IT", 14, "Tutti i dipendenti avevano completato la formazione sulla sicurezza a gennaio."],
    ["ja-JP", 2, "モデルの学習には21日かかり、1.5兆トークンを使用しました。"],
    ["ja-JP", 14, "全従業員が1月にセキュリティ研修を完了していました。"],
    ["ja-JP", 16, "安全性に影響はありませんでしたが、モデルの推論は3時間オフラインになりました。"],
    ["ko-KR", 2, "모델 학습에는 21일이 걸렸으며 1.5조 개의 토큰을 사용했습니다."],
    ["ko-KR", 9, "프롬프트 인젝션은 웹 페이지를 읽는 에이전트에게 여전히 가장 큰 안전성 위험입니다."],
    ["ko-KR", 11, "첨부 파일은 CVE-2031-20417을 악용하여 updater.dll이라는 파일을 기록했습니다."],
  ];
  it.each(edits)("%s line %i: the rule edit reads right", (locale, id, text) => {
    const b = sample(locale);
    const edit = ruleEdit(b, id - 1);
    expect(edit.text).toBe(text);
    expect(edit.left).toEqual([]);
  });
});

describe("a late answer from the project team", () => {
  // Source lines with "safety": 3 6 8 9 16. With "security": 8 10 13 14 17.
  it("finds the clash without being told: two source terms, one target word", () => {
    const asked = (l: Locale) => openQuestions(sample(l)).filter((q) => q.kind === "term").map((q) => [q.entryIds.map((id) => sample(l).entries.find((e) => e.id === id)!.term), q.lineIds]);
    expect(asked("de-DE")).toEqual([[["safety", "security"], [3, 6, 8, 9, 10, 13, 14, 16, 17]]]);
    expect(asked("ja-JP")).toEqual([[["reasoning", "inference"], [1, 5, 6, 7, 16]]]);
  });
  it("brings back the five safety lines and leaves the security lines closed", () => {
    const b = confirmAll(sample("de-DE"));
    const r = answerTerm(b, entry(b, "safety").id, { base: "KI-Sicherheit", gender: "f" });
    expect(r.report.reopened).toEqual([3, 6, 8, 9, 16]);
    expect(r.batch.lines.filter((l) => l.confirmed).map((l) => l.id)).toEqual([1, 2, 4, 5, 7, 10, 11, 12, 13, 14, 15, 17]);
    // "Sicherheit" stands in 3 6 8 9 10 13 14 16 17: four of the nine must not be touched.
    expect(r.report.searchHits).toEqual([3, 6, 8, 9, 10, 13, 14, 16, 17]);
    expect(r.report.falseHits).toEqual([10, 13, 14, 17]);
  });
  it("edits only the word that stands for safety, in place", () => {
    const b = confirmAll(sample("de-DE"));
    const next = answerTerm(b, entry(b, "safety").id, { base: "KI-Sicherheit", gender: "f" }).batch;
    expect(ruleEdit(next, 7).text).toBe("KI-Sicherheit und Sicherheit werden von zwei getrennten Teams geprüft.");
    expect(ruleEdit(next, 2).text).toBe("Die KI-Sicherheitsevaluierungen liefen vor jedem Release Candidate.");
  });
  it("changes the other word when the team says so", () => {
    const b = confirmAll(sample("de-DE"));
    const r = answerTerm(b, entry(b, "security").id, { base: "Cybersicherheit", gender: "f" });
    expect(r.report.reopened).toEqual([8, 10, 13, 14, 17]);
    expect(ruleEdit(r.batch, 7).text).toBe("Sicherheit und Cybersicherheit werden von zwei getrennten Teams geprüft.");
  });
  it("reopens nothing when one word may stand for both", () => {
    const b = confirmAll(sample("de-DE"));
    expect(answerTerm(b, entry(b, "safety").id, { base: "Sicherheit", gender: "f" }).report.reopened).toEqual([]);
  });
  it("Japanese: reasoning changes, inference stays, also inside one line", () => {
    const b = confirmAll(sample("ja-JP"));
    const r = answerTerm(b, entry(b, "reasoning").id, { base: "リーズニング" });
    expect(r.report.reopened).toEqual([1, 5, 6]);
    expect(r.report.falseHits).toEqual([7, 16]);
    expect(ruleEdit(r.batch, 4).text).toBe("リーズニングが長くなると、ステップごとに推論コストが増えるため、各回答が遅くなります。");
  });
  it("Korean: the particle after the word follows its last sound", () => {
    const b = confirmAll(sample("ko-KR"));
    const r = answerTerm(b, entry(b, "inference").id, { base: "인퍼런스" });
    expect(r.report.reopened).toEqual([5, 7, 16]);
    expect(ruleEdit(r.batch, 6).text).toBe("인퍼런스는 현재 초당 12,000개의 토큰 속도로 실행됩니다.");
    expect(ruleEdit(r.batch, 15).text).toContain("모델 인퍼런스가 3시간");
  });
  it.each(LOCALES)("%s: every reopened line can be closed again", (locale) => {
    const b = confirmAll(sample(locale));
    const q = openQuestions(b).find((x) => x.kind === "term")!;
    for (const id of q.entryIds) {
      const e = b.entries.find((x) => x.id === id)!;
      for (const option of e.options) {
        const r = answerTerm(b, id, option);
        expect(r.report.reopened.length).toBeGreaterThan(0);
        for (const n of r.report.reopened) {
          const i = n - 1;
          const text = ruleEdit(r.batch, i).text;
          const done = { ...r.batch, lines: r.batch.lines.map((l, k) => (k === i ? { ...l, target: text } : l)) };
          expect(blocking(done, i).map((f) => f.message), `${option.base}: ${text}`).toEqual([]);
        }
      }
    }
  });
});

describe("numbers are compared by value", () => {
  const values = (t: string, l: Locale | "en") => readNumbers(t, l).map((n) => n.value);
  it("knows that a trillion has another name in Europe", () => {
    expect(values("1.5 trillion", "en")).toEqual([1.5e12]);
    expect(values("1,5 Billionen", "de-DE")).toEqual([1.5e12]);
    expect(values("1,5 Trillionen", "de-DE")).toEqual([1.5e18]);
    expect(values("1\u202f500 milliards", "fr-FR")).toEqual([1.5e12]);
    expect(values("mil millones, 2 mil millones", "es-ES")).toEqual([2e9]);
  });
  it("reads East Asian units", () => {
    expect(values("1.5兆", "ja-JP")).toEqual([1.5e12]);
    expect(values("1万2000", "ja-JP")).toEqual([12000]);
    expect(values("5천만", "ko-KR")).toEqual([5e7]);
    expect(blocking(one("ja-JP", "It has 1.2 billion users.", "ユーザーは12億人です。"))).toEqual([]);
  });
  it("tells a decimal comma from a thousands comma", () => {
    expect(values("12,000", "es-ES")).toEqual([12]);
    expect(blocking(one("es-ES", "It costs 12,000 euros.", "Cuesta 12,000 euros."))[0].message).toMatch(/12\.000/);
    expect(blocking(one("de-DE", "It took 1.5 hours.", "Es dauerte 1.5 Stunden."))[0].message).toMatch(/1,5/);
  });
  it("accepts a number written as a word, and asks when one is lost", () => {
    expect(blocking(one("fr-FR", "It took 3 hours.", "Cela a pris trois heures."))).toEqual([]);
    expect(blocking(one("fr-FR", "It took 3 hours.", "Cela a pris des heures."))).toHaveLength(1);
  });
  it("writes numbers the way the locale does", () => {
    expect(formatNumber(12000, "", "de-DE")).toBe("12.000");
    expect(formatNumber(1.5e12, "trillion", "es-ES")).toBe("1,5 billones");
    expect(formatNumber(1.5e12, "trillion", "ko-KR")).toBe("1.5조");
  });
});

describe("a swap takes the grammar around the word with it", () => {
  const swap = (locale: Locale, text: string, word: string, from: Form, to: Form) => {
    const at = text.indexOf(word);
    return swapWord(text, { start: at, end: at + word.length }, from, to, locale).text;
  };
  const f = (base: string, gender?: Form["gender"], plural?: string): Form => ({ base, gender, plural });
  it("German articles by case", () => {
    const [t, s] = [f("Training", "n", "Trainings"), f("Schulung", "f", "Schulungen")];
    expect(swap("de-DE", "Nach dem Training ging es weiter.", "Training", t, s)).toBe("Nach der Schulung ging es weiter.");
    expect(swap("de-DE", "Die Dauer des Trainings", "Trainings", t, s)).toBe("Die Dauer der Schulung");
    expect(swap("de-DE", "zum Training", "Training", t, s)).toBe("zur Schulung");
    expect(swap("de-DE", "Das Trainingsprogramm", "Trainingsprogramm", t, s)).toBe("Das Schulungsprogramm");
    expect(swap("de-DE", "Die Sicherheitsevaluierungen", "Sicherheitsevaluierungen", f("Sicherheit", "f"), f("Safety", "f"))).toBe("Die Safety-Evaluierungen");
  });
  it("Spanish, French and Italian contractions", () => {
    expect(swap("es-ES", "al entrenamiento", "entrenamiento", f("entrenamiento", "m"), f("formación", "f"))).toBe("a la formación");
    expect(swap("es-ES", "durante del entrenamiento", "entrenamiento", f("entrenamiento", "m"), f("formación", "f"))).toBe("durante de la formación");
    expect(swap("fr-FR", "Fin de l'entraînement", "entraînement", f("entraînement", "m"), f("formation", "f"))).toBe("Fin de la formation");
    expect(swap("fr-FR", "coût d'entraînement", "entraînement", f("entraînement", "m"), f("formation", "f"))).toBe("coût de formation");
    expect(swap("fr-FR", "de la formation", "formation", f("formation", "f"), f("affinage", "m"))).toBe("de l'affinage");
    expect(swap("it-IT", "dell'addestramento", "addestramento", f("addestramento", "m"), f("formazione", "f"))).toBe("della formazione");
    expect(swap("it-IT", "della formazione", "formazione", f("formazione", "f"), f("addestramento", "m"))).toBe("dell'addestramento");
  });
  it("Korean particles", () => {
    expect(swap("ko-KR", "추론을 합니다", "추론", f("추론"), f("사고"))).toBe("사고를 합니다");
    expect(swap("ko-KR", "추론으로 답합니다", "추론", f("추론"), f("사고"))).toBe("사고로 답합니다");
  });
  it("leaves an article alone when the case cannot be known, and says so", () => {
    const r = swapWord("Wegen der Schulung", { start: 10, end: 18 }, f("Schulung", "f"), f("Training", "n"), "de-DE");
    expect(r.text).toBe("Wegen der Training");
    expect(r.note).toMatch(/article/i);
  });
});

describe("text and glossaries of the reader", () => {
  it("accepts inflected and compound forms of an approved word", () => {
    const g = "term\tmeaning\tclue words\tapproved\nattack\t\t\tAngriff (m; Angriffe)\nincident\t\t\tVorfall (m)\nmethod\t\t\tMethode (f)";
    expect(blocking(one("de-DE", "The attacks and incidents use new methods.", "Die Cyberangriffe und Vorfälle nutzen neue Methoden.", g))).toEqual([]);
    const es = "attack\tataque\nevaluation\tevaluación";
    expect(blocking(one("es-ES", "The attacks need evaluations.", "Los ataques necesitan evaluaciones.", es))).toEqual([]);
    const it_ = "attack\tattacco\nmodel\tmodello";
    expect(blocking(one("it-IT", "Attacks on models", "Attacchi ai modelli", it_))).toEqual([]);
  });
  it("tells an approved word from a banned one with the same stem", () => {
    const g = "term\tmeaning\tclue words\tapproved\tdo not use\ncost\t\t\tcoste (m; costes)\tcosto (m; costos)";
    expect(blocking(one("es-ES", "The costs grow.", "Los costes aumentan.", g))).toEqual([]);
    expect(blocking(one("es-ES", "The costs grow.", "Los costos aumentan.", g)).length).toBeGreaterThan(0);
  });
  it("still sees a term that is missing", () => {
    const f = blocking(one("es-ES", "The attack failed.", "El asalto falló.", "attack\tataque"));
    expect(f).toHaveLength(1);
    expect(f[0].message).toContain("ataque");
  });
  it("reads quoted commas, and names a row it cannot use", () => {
    const g = parseGlossary('term,meaning,clue words,approved\n"attack","one, or many",,Angriff\n,,,Wort\n');
    expect(g.entries).toHaveLength(1);
    expect(g.entries[0].reading).toBe("one, or many");
    expect(g.problems).toEqual(["Row 3 has no source term."]);
  });
  it("asks for a word when the glossary has none", () => {
    const b = one("de-DE", "The payload was small.", "Die Nutzlast war klein.", "term\tmeaning\tclue words\tapproved\npayload\t\t\t");
    expect(blocking(b)).toEqual([]);
    expect(openQuestions(b).map((q) => q.kind)).toEqual(["no-word"]);
  });
  it("flags an empty line and an untranslated one", () => {
    expect(blocking(one("de-DE", "The model failed.", " "))[0].kind).toBe("empty");
    expect(blocking(one("de-DE", "The model failed.", "The model failed."))[0].kind).toBe("empty");
  });
  it("does not trip over characters that mean something in a pattern", () => {
    expect(() => blocking(one("fr-FR", "C++ (new) [x] a|b $1 \\d", "C++ (nouveau) [x] a|b $1 \\d", "C++ (new)\tC++ ($&)\n[x]\t*"))).not.toThrow();
  });
  it("spelling of another region is caught", () => {
    expect(ruleEdit(one("es-ES", "The computer costs more.", "La computadora cuesta más."), 0).text).toContain("ordenador");
    expect(blocking(one("fr-FR", "Send an e-mail.", "Envoyez un courriel."))).toHaveLength(1);
  });
});

describe("a model's edit is taken only when the same checks pass", () => {
  const b = sample("de-DE");
  it("takes a good one", () => {
    expect(acceptModelEdit(b, 13, "Alle Beschäftigten hatten ihre Sicherheitsschulung im Januar abgeschlossen.")).toBe("");
  });
  it("refuses a wrong term, a lost number, a changed name, an essay and an echo", () => {
    expect(acceptModelEdit(b, 13, "Alle Beschäftigten hatten ihr Sicherheitstraining im Januar abgeschlossen.")).toMatch(/Schulung/);
    expect(acceptModelEdit(b, 1, "Das Training des Modells dauerte 21 Tage.")).toMatch(/1\.5 trillion/);
    expect(acceptModelEdit(b, 10, "Der Anhang nutzte CVE-2031-20417 aus und schrieb eine Datei namens update.dll.")).toMatch(/updater\.dll/);
    expect(acceptModelEdit(b, 13, "Alle hatten ihre Sicherheitsschulung im Januar abgeschlossen. ".repeat(5))).toMatch(/long/);
    expect(acceptModelEdit(b, 13, b.lines[13].target)).not.toBe("");
  });
});
