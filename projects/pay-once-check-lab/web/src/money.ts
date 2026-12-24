export const money = (cents: number) =>
  (cents / 100).toLocaleString("en-US", { style: "currency", currency: "USD" });

const ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen " +
  "seventeen eighteen nineteen").split(" ");
const TENS = ["", "", ...("twenty thirty forty fifty sixty seventy eighty ninety".split(" "))];

function words(n: number): string {
  if (n < 20) return ONES[n];
  if (n < 100) return TENS[Math.floor(n / 10)] + (n % 10 ? "-" + ONES[n % 10] : "");
  if (n < 1000) return `${ONES[Math.floor(n / 100)]} hundred` + (n % 100 ? " " + words(n % 100) : "");
  const [size, name] = n < 1_000_000 ? [1000, "thousand"] : [1_000_000, "million"];
  return `${words(Math.floor(n / size))} ${name}` + (n % size ? " " + words(n % size) : "");
}

/** The line a check carries under the payee, such as "One thousand two hundred fifty and 00/100". */
export function amountInWords(cents: number): string {
  const text = words(Math.floor(cents / 100));
  return `${text[0].toUpperCase()}${text.slice(1)} and ${String(cents % 100).padStart(2, "0")}/100`;
}

/** Cents from what somebody typed, or null. Never goes through a fraction, so nothing is rounded. */
export function parseMoney(text: string): number | null {
  const m = /^\$?\s*(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d{2}))?$/.exec(text.trim());
  if (!m) return null;
  const cents = Number(m[1].replaceAll(",", "")) * 100 + Number(m[2] ?? 0);
  return cents > 0 && cents <= 100_000_000 ? cents : null;
}
