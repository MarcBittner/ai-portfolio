import { chat } from "./llm.ts";
import { LANGS, type Lang } from "./phrases.ts";

export type Faults = { slowFirstTry: boolean; dropsPlaceholders: boolean };
export type Provider = { text: string; provider: string };

const DICT: Record<string, Record<Lang, string>> = {
  "Harbor Coffee": { es: "Harbor Coffee", de: "Harbor Coffee", fr: "Harbor Coffee" },
  "Fresh roasted, shipped weekly": { es: "Tostado fresco, enviado cada semana", de: "Frisch geröstet, wöchentlich versandt", fr: "Torréfié frais, expédié chaque semaine" },
  "Add to cart": { es: "Añadir al carrito", de: "In den Warenkorb", fr: "Ajouter au panier" },
  "Your cart has {count} items": { es: "Tu carrito tiene {count} artículos", de: "Dein Warenkorb enthält {count} Artikel", fr: "Votre panier contient {count} articles" },
  "Checkout": { es: "Pagar", de: "Zur Kasse", fr: "Paiement" },
  "Subscribe and save 10%": { es: "Suscríbete y ahorra un 10%", de: "Abonniere und spare 10%", fr: "Abonnez-vous et économisez 10%" },
  "Single origin": { es: "Origen único", de: "Einzelherkunft", fr: "Origine unique" },
  "Free returns within 30 days": { es: "Devoluciones gratis en 30 días", de: "Kostenlose Rückgabe innerhalb von 30 Tagen", fr: "Retours gratuits sous 30 jours" },
};

export async function translate(source: string, lang: Lang, attempt: number, faults: Faults): Promise<Provider> {
  if (faults.slowFirstTry && attempt === 0) throw new Error("machine translation provider timed out");
  const known = DICT[source]?.[lang];
  if (known) {
    const text = faults.dropsPlaceholders ? known.replace(/\{[a-z]+\}/g, "") : known;
    return { text, provider: "machine translation (built-in glossary)" };
  }
  const r = await chat(
    `Translate the user's text from English to ${LANGS[lang]}. Keep every {placeholder} and number exactly as written. Reply with the translation only.`,
    source,
    80,
  );
  if ("error" in r) throw new Error(r.error);
  return { text: r.text.replace(/^["“]|["”]$/g, "").split("\n")[0].trim(), provider: `LLM (${r.source})` };
}
