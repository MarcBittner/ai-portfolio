import { Values } from "./types";

const flat = (t: string) => t.replace(/\s+/g, " ");

export function readWithRules(text: string): Values {
  const t = flat(text);
  const pick = (re: RegExp) => re.exec(t)?.[1]?.trim();
  const v: Values = {
    deedType: pick(/\b((?:SPECIAL WARRANTY|WARRANTY|QUITCLAIM|GRANT|TRUSTEE'S) DEED)\b/i),
    grantor: pick(/\bbetween (.{2,160}?), Grantor\b/i),
    grantee: pick(/\bGrantor, and (.{2,160}?), Grantee\b/i),
    parcelId: pick(/\bParcel (?:ID|No\.?|Number)\s*:?\s*([0-9A-Za-z]{2}-[0-9A-Za-z]{3}-[0-9A-Za-z]{3})\b/i),
    deedDate: pick(/\bdated ((?:January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2}, \d{4})/i),
    price: pick(/\bsum of (\$[\d,]+(?:\.\d\d)?)/i),
  };
  return Object.fromEntries(Object.entries(v).filter(([, x]) => x)) as Values;
}
