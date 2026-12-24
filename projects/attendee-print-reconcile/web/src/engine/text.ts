const DAY_NAMES = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export const DAY = 86_400_000;

/** Large files compare the same few thousand texts over and over. */
function remembered(f: (s: string) => string): (s: string) => string {
  const known = new Map<string, string>();
  return (s) => {
    let v = known.get(s);
    if (v === undefined) {
      if (known.size > 60_000) known.clear();
      known.set(s, (v = f(s)));
    }
    return v;
  };
}

export const norm = remembered((s) =>
  s
    .normalize("NFD")
    .replace(/\p{M}/gu, "")
    .toLowerCase()
    .replace(/ß/g, "ss")
    .replace(/ø/g, "o")
    .replace(/ł/g, "l")
    .replace(/æ/g, "ae")
    .replace(/['’.]/g, "")
    .replace(/[^\p{L}\p{N}]+/gu, " ")
    .trim(),
);

const SUFFIX = /\s(inc|incorporated|llc|llp|lp|ltd|limited|corp|corporation|co|company|plc|ag|gmbh|sa|nv|na)$/;
export const normCompany = remembered((s) => {
  let c = norm(s).replace(/^the\s/, "");
  while (SUFFIX.test(c)) c = c.replace(SUFFIX, "");
  return c;
});

const SHORT_FORMS = [
  "daniel dan danny", "robert rob bob bobby", "william will bill billy liam", "richard rich rick dick", "james jim jimmy jamie", "john jack johnny", "jonathan jon",
  "michael mike mick", "thomas tom tommy", "christopher chris", "matthew matt", "andrew andy drew", "anthony tony", "joseph joe joey", "edward ed eddie ted",
  "charles charlie chuck", "steven steve", "stephen steve", "kenneth ken kenny", "gregory greg", "benjamin ben", "samuel sam", "alexander alex", "nicholas nick",
  "timothy tim", "patrick pat", "peter pete", "david dave", "ronald ron", "donald don", "lawrence larry", "jeffrey jeff", "theodore ted theo", "zachary zach",
  "elizabeth liz beth lizzie eliza betsy", "katherine kate kathy katie", "catherine cate cathy kate", "margaret maggie meg peggy", "jennifer jen jenny", "jessica jess",
  "susan sue susie", "patricia pat patty trish", "deborah deb debbie", "rebecca becky becca", "victoria vicky tori", "alexandra alex sandra", "samantha sam",
  "stephanie steph", "christina chris tina", "kimberly kim", "pamela pam", "cynthia cindy", "abigail abby", "natalie nat", "gabriella gabby",
].map((g) => new Set(g.split(" ")));

export type Close = "equal" | "near" | "no";

/** Equal, one letter apart (long enough to be a slip), or different. */
export function spelled(a: string, b: string): Close {
  if (a === b) return "equal";
  if (Math.min(a.length, b.length) < 4 || Math.abs(a.length - b.length) > 1) return "no";
  let i = 0;
  while (i < a.length && i < b.length && a[i] === b[i]) i++;
  let x = a.length - 1, y = b.length - 1;
  while (x >= i && y >= i && a[x] === b[y]) x--, y--;
  const swapped = x - i === 1 && y - i === 1 && a[i] === b[y] && a[x] === b[i];
  return Math.max(x, y) - i <= 0 || swapped ? "near" : "no";
}

/** `equal` also covers a known short form (Dan for Daniel) and a dropped middle name. */
export function firstNames(a: string, b: string): Close {
  if (!a || !b) return "no";
  if (a === b || a.startsWith(b + " ") || b.startsWith(a + " ")) return "equal";
  const [x, y] = [a.split(" ")[0], b.split(" ")[0]];
  if (SHORT_FORMS.some((g) => g.has(x) && g.has(y))) return "equal";
  if ((x.length === 1 || y.length === 1) && x[0] === y[0]) return "near";
  return spelled(a, b);
}

const PARTICLES = new Set(["van", "von", "der", "den", "de", "di", "da", "del", "la", "le", "ten", "ter", "al", "bin", "ibn"]);
const HONORIFIC = /^(dr|prof|professor|mr|mrs|ms|mx|sir|dame|rev|hon)\.?\s+/i;
const AFTER = /[,\s]+(jr|sr|ii|iii|iv|phd|ph\.d|md|m\.d|cfa|cpa|esq|mba|cfp)\.?$/i;

export function parseName(full: string): { first: string; last: string } {
  let s = full.replace(/\s+/g, " ").trim();
  while (HONORIFIC.test(s)) s = s.replace(HONORIFIC, "");
  while (AFTER.test(s)) s = s.replace(AFTER, "");
  if (s.includes(",")) {
    const [last, ...rest] = s.split(",");
    let first = rest.join(" ").trim();
    while (HONORIFIC.test(first)) first = first.replace(HONORIFIC, "");
    return { first, last: last.trim() };
  }
  const words = s.split(" ");
  if (words.length < 2) return { first: "", last: s };
  let at = words.length - 1;
  while (at > 1 && PARTICLES.has(words[at - 1].toLowerCase())) at--;
  return { first: words.slice(0, at).join(" "), last: words.slice(at).join(" ") };
}

// The 0x80 to 0x9f block of Windows-1252, where broken accents hide.
const CP1252 = "€\u0081‚ƒ„…†‡ˆ‰Š‹Œ\u008dŽ\u008f\u0090‘’“”•–—˜™š›œ\u009džŸ";

/** Undoes UTF-8 text that was opened as Windows-1252 (MÃ¼ller), and leaves everything else alone. */
export function repairAccents(s: string): string {
  if (!/[ÂÃÄÅ][^\x00-\x7f]/.test(s)) return s;
  const bytes: number[] = [];
  for (const ch of s) {
    const at = CP1252.indexOf(ch), code = ch.codePointAt(0)!;
    if (at >= 0) bytes.push(0x80 + at);
    else if (code < 256) bytes.push(code);
    else return s;
  }
  try {
    return new TextDecoder("utf-8", { fatal: true }).decode(new Uint8Array(bytes));
  } catch {
    return s;
  }
}

const cap = (w: string) => w.charAt(0).toUpperCase() + w.slice(1);

/** Restores capitals in a name typed all in one case. A mixed-case name is a person's own choice and stays. */
export function fixCase(s: string, keepInitials = false): string {
  if (!/\p{L}/u.test(s) || (s !== s.toUpperCase() && s !== s.toLowerCase())) return s;
  if (keepInitials && s === s.toUpperCase() && s.replace(/[^\p{L}]/gu, "").length <= 2) return s;
  const words = s.toLowerCase().split(" ");
  return words
    .map((w, i) =>
      i < words.length - 1 && PARTICLES.has(w)
        ? w
        : w.split("-").map((p) => p.split("'").map(cap).join("'").replace(/^Mc(\p{L})/u, (_, c) => "Mc" + c.toUpperCase())).join("-"),
    )
    .join(" ");
}

/** Dates are read as the wall clock of the export; slash dates are month first. */
export function when(s: string): number | null {
  const m =
    /^(\d{4})-(\d{1,2})-(\d{1,2})(?:[T ](\d{1,2}):(\d{2}))?/.exec(s.trim()) ??
    /^(\d{1,2})\/(\d{1,2})\/(\d{4})(?:,?\s+(\d{1,2}):(\d{2})(?::\d{2})?\s*([ap]m)?)?/i.exec(s.trim());
  if (!m) return null;
  const iso = m[1].length === 4;
  const [y, mo, d] = iso ? [m[1], m[2], m[3]].map(Number) : [m[3], m[1], m[2]].map(Number);
  let h = Number(m[4] ?? 0);
  const half = iso ? "" : (m[6] ?? "").toLowerCase();
  if (half === "pm" && h < 12) h += 12;
  if (half === "am" && h === 12) h = 0;
  const t = Date.UTC(y, mo - 1, d, h, Number(m[5] ?? 0));
  const back = new Date(t);
  return back.getUTCMonth() === mo - 1 && back.getUTCDate() === d ? t : null;
}

export function say(t: number | null): string {
  if (t === null) return "no date";
  const d = new Date(t);
  const two = (n: number) => String(n).padStart(2, "0");
  return `${DAY_NAMES[d.getUTCDay()]} ${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]}, ${two(d.getUTCHours())}:${two(d.getUTCMinutes())}`;
}
