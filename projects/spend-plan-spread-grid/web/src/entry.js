const LARGEST = 1e12;

/**
 * "17.2m" sets a total, "-1.2m" and "+500k" move it, "-5%" scales it.
 * @param {string} text
 * @returns {{op: "set" | "add" | "pct", amount: number} | {error: string}}
 */
export function parseEntry(text) {
  const clean = text.trim().replace("−", "-").replace(/\s+/g, "").toLowerCase();
  if (!clean) return { error: "Type a total such as 17.2m, or a change such as -1.2m or -5%." };
  const match = /^([+-]?)\$?(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?([km%]?)$/.exec(clean);
  const typed = text.trim();
  if (!match) return { error: `"${typed.length > 30 ? `${typed.slice(0, 30)}…` : typed}" is not an amount. Try 17.2m, -1,200,000 or -5%.` };
  const [, sign, digits, decimals = "", unit] = match;
  const number = Number(digits.replaceAll(",", "") + decimals);
  const signed = sign === "-" ? -number : number;
  if (unit === "%") {
    if (!sign) return { error: "Start a percentage with + or -." };
    if (signed < -100 || signed > 1000) return { error: "A percentage must be between -100% and +1000%." };
    return { op: "pct", amount: signed };
  }
  const dollars = signed * (unit === "m" ? 1e6 : unit === "k" ? 1e3 : 1);
  const amount = Math.round(dollars);
  if (Math.abs(dollars - amount) > 1e-3) return { error: "Use whole dollars." };
  if (Math.abs(amount) > LARGEST) return { error: "That is more than this plan can hold." };
  return { op: sign ? "add" : "set", amount };
}
