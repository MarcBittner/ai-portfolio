import { findForms } from "./match";
import { swapWord } from "./grammar";
import { withoutNames } from "./text";
import type { Edit, Form, Locale } from "./types";

export interface StyleFault { message: string; fix: () => Edit | null }
type Region = [wrong: Form, right: Form, where: string][];
const f = (base: string, gender?: Form["gender"], plural?: string): Form => ({ base, gender, plural });

const REGION: Partial<Record<Locale, Region>> = {
  "es-ES": [
    [f("computadora", "f", "computadoras"), f("ordenador", "m", "ordenadores"), "Latin America"],
    [f("celular", "m", "celulares"), f("móvil", "m", "móviles"), "Latin America"],
    [f("costo", "m", "costos"), f("coste", "m", "costes"), "Latin America"],
  ],
  "fr-FR": [
    [f("courriel", "m", "courriels"), f("e-mail", "m", "e-mails"), "Canada"],
    [f("clavardage", "m"), f("chat", "m"), "Canada"],
  ],
};
const SWISS: Record<string, string> = {
  ausser: "außer", ausserdem: "außerdem", ausserhalb: "außerhalb", gross: "groß", grosse: "große", grossen: "großen", grosser: "großer", grosses: "großes",
  massnahme: "Maßnahme", massnahmen: "Maßnahmen", schliesslich: "schließlich", ausschliesslich: "ausschließlich", gemäss: "gemäß", heisst: "heißt", weiss: "weiß", strasse: "Straße", grösse: "Größe", grösste: "größte", grössten: "größten",
};

/** The style rules of each locale. Each rule brings its own edit. */
export function styleFaults(target: string, locale: Locale): StyleFault[] {
  const out: StyleFault[] = [];
  const bare = withoutNames(target);
  const at = (re: RegExp, message: (m: RegExpMatchArray) => string, next: (m: RegExpMatchArray) => string) => {
    const m = bare.match(re);
    if (!m) return;
    out.push({ message: message(m), fix: () => {
      const to = next(m);
      return { text: target.slice(0, m.index) + to + target.slice(m.index! + m[0].length), change: `“${m[0]}” to “${to}”` };
    } });
  };
  if (locale === "de-DE" || locale === "es-ES" || locale === "fr-FR") {
    const space = locale === "fr-FR" ? "\u202f" : "\u00a0";
    at(/(\d)(| )%/, () => "A number and % need a no-break space between them.", (m) => `${m[1]}${space}%`);
  } else at(/(\d)[ \u00a0\u202f]+%/, () => "No space before %.", (m) => `${m[1]}%`);

  if (locale === "de-DE") {
    at(new RegExp(`(?<!\\p{L})(${Object.keys(SWISS).join("|")})(?!\\p{L})`, "iu"),
      (m) => `“${m[0]}” is the Swiss spelling. Germany writes “${SWISS[m[0].toLowerCase()]}”.`,
      (m) => { const t = SWISS[m[0].toLowerCase()]; return /^\p{Lu}/u.test(m[0]) ? t.charAt(0).toUpperCase() + t.slice(1) : t; });
  }
  if (locale === "fr-FR") {
    at(/([\p{L}\d»)])(| )([;:!?])(?=\s|$)/u, (m) => `French needs a no-break space before “${m[3]}”.`, (m) => `${m[1]}${m[3] === ":" ? "\u00a0" : "\u202f"}${m[3]}`);
  }
  if (locale === "it-IT") {
    at(/(?<!\p{L})E['’](?=\s)/u, () => "Write È, not E with an apostrophe.", () => "È");
    at(/(?<!\p{L})(perch|poich|affinch|finch)è(?!\p{L})/iu, (m) => `“${m[0]}” takes the other accent: ${m[1]}é.`, (m) => `${m[1]}é`);
  }
  if (locale === "ja-JP") {
    at(/([\p{sc=Hiragana}\p{sc=Katakana}\p{sc=Han}])([,.])(?=[\p{sc=Hiragana}\p{sc=Katakana}\p{sc=Han}]|$)/u,
      (m) => `Japanese text takes “${m[2] === "," ? "、" : "。"}”, not “${m[2]}”.`, (m) => `${m[1]}${m[2] === "," ? "、" : "。"}`);
    at(/[\uff66-\uff9f]+/, () => "Half-width katakana. Write it full width.", (m) => m[0].normalize("NFKC"));
  }
  if (locale === "ko-KR") at(/[。、]/, (m) => `Korean text takes “${m[0] === "。" ? "." : ","}”, not “${m[0]}”.`, (m) => (m[0] === "。" ? "." : ", "));

  for (const [wrong, right, where] of REGION[locale] ?? []) {
    // With the right word in the list, "costes" is not taken for a form of "costo".
    const hit = findForms(bare, [wrong, right], locale).find((h) => h.form === wrong);
    if (hit) out.push({ message: `“${target.slice(hit.start, hit.end)}” is the word used in ${where}. Here it is “${right.base}”.`, fix: () => swapWord(target, hit, wrong, right, locale) });
  }
  return out;
}
