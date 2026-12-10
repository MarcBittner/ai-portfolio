import { Field, FIELDS, FieldResult, Parcel, Reading, Values } from "./types";

export const THRESHOLD = 0.85;
const PARCEL = /^\d{2}-\d{3}-\d{3}$/;

const norm = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();

export const appearsIn = (text: string, value: string) => norm(value) !== "" && ` ${norm(text)} `.includes(` ${norm(value)} `);

// Middle initials and trustee wording differ between a deed and a roll entry.
const nameKey = (s: string) => norm(s.split(/,? as trustee\b/i)[0]).split(" ").filter((w) => w.length > 1).join(" ");

export const sameName = (a: string, b: string) => nameKey(a) === nameKey(b);

export const repairParcel = (s: string) => s.replace(/[Oo]/g, "0").replace(/[Il|]/g, "1").replace(/S/g, "5").replace(/B/g, "8");

export function check(text: string, rules: Values, model: Values | null, roll: Parcel[]): Reading {
  const fields: FieldResult[] = FIELDS.map((field) => merge(field, text, rules[field], model?.[field], model !== null));
  const get = (f: Field) => fields.find((x) => x.field === f)!;
  const cap = (r: FieldResult, max: number, note: string) => {
    r.confidence = Math.min(r.confidence, max);
    r.notes.push(note);
  };

  const parcel = get("parcelId");
  let record: Parcel | undefined;
  if (parcel.value) {
    const repaired = repairParcel(parcel.value);
    record = roll.find((p) => p.parcelId === repaired);
    if (!PARCEL.test(parcel.value)) {
      cap(parcel, 0.35, "Contains letters where digits belong, likely a scanning error.");
      if (record) parcel.suggestion = record.parcelId;
    } else if (!record) cap(parcel, 0.3, "No parcel with this number on the tax roll.");
  }

  const grantor = get("grantor");
  if (grantor.value) {
    if (record && !sameName(grantor.value, record.owner)) cap(grantor, 0.4, `The tax roll shows ${record.owner} as owner of this parcel.`);
    if (/\btrustee\b/i.test(grantor.value)) cap(grantor, 0.6, "Signed as a trustee: confirm authority to sell.");
  }

  const price = get("price");
  if (price.value && Number(price.value.replace(/[^\d.]/g, "")) < 1000) cap(price, 0.5, "Token amount, probably not a market sale.");

  const flags: string[] = [];
  if (/\bundivided\b[^.]{0,60}\binterest\b/i.test(text)) flags.push("Partial interest: the current owner keeps a share.");

  const ready = flags.length === 0 && fields.every((f) => f.confidence >= THRESHOLD);
  return { fields, flags, status: ready ? "ready" : "review" };
}

function merge(field: Field, text: string, rule: string | undefined, ai: string | undefined, modelRan: boolean): FieldResult {
  const notes: string[] = [];
  let aiValue = ai;
  if (aiValue && !appearsIn(text, aiValue)) {
    notes.push(`The model proposed "${aiValue}", which is not in the document. Discarded.`);
    aiValue = undefined;
  }
  if (rule && aiValue) {
    if (norm(rule) === norm(aiValue)) return { field, value: rule, confidence: 0.99, notes: [...notes, "Rules and model agree."] };
    return { field, value: rule, confidence: 0.6, notes: [...notes, `The model read "${aiValue}".`] };
  }
  if (rule) return { field, value: rule, confidence: modelRan ? 0.88 : 0.92, notes: [...notes, modelRan ? "Found by the rules only." : "Found by the rules."] };
  if (aiValue) return { field, value: aiValue, confidence: 0.7, notes: [...notes, "Found by the model only."] };
  return { field, value: null, confidence: 0, notes: [...notes, "Not found in the deed."] };
}
