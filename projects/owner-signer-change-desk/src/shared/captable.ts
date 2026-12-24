import { sameName, type Edit } from "./edits";
import { KINDS, type Application, type Kind } from "./model";

type Row = Extract<Edit, { kind: "captable" }>["rows"][number];

function cells(line: string): string[] {
  const sep = line.includes("\t") ? "\t" : ",";
  const out: string[] = [];
  let cell = "";
  let quoted = false;
  for (let i = 0; i < line.length; i++) {
    const c = line[i];
    if (c === '"' && quoted && line[i + 1] === '"') {
      cell += '"';
      i++;
    } else if (c === '"') quoted = !quoted;
    else if (c === sep && !quoted) {
      out.push(cell.trim());
      cell = "";
    } else cell += c;
  }
  return [...out, cell.trim()];
}

const ENTITY = /\b(inc|llc|llp|lp|ltd|corp|corporation|company|co|plc|gmbh|holdings|partners|capital|ventures|fund)\.?$/i;

/** Reads "owner, owns part of, percent, kind" lines, the kind being optional, as copied from a spreadsheet. */
export function parseCapTable(text: string, app: Application): { rows: Row[]; errors: string[] } {
  const errors: string[] = [];
  const read: { line: number; owner: string; of: string; bps: number; kind?: Kind }[] = [];
  let first = true;
  text.split(/\r?\n/).forEach((raw, i) => {
    if (!raw.trim()) return;
    const c = cells(raw);
    const header = first && c.length >= 3 && !/\d/.test(c[2]) && /percent|share|%/i.test(c[2]);
    first = false;
    if (header) return;
    const at = `Line ${i + 1}:`;
    if (c.length !== 3 && c.length !== 4) return void errors.push(`${at} expected owner, owns part of, percent, and if you like the kind. Put names that contain a comma in quotes.`);
    const [owner, of, share, kindText] = c;
    const kind = KINDS.find((k) => k === kindText?.toLowerCase());
    const m = /^(\d{1,3}(?:\.\d{1,2})?)\s*%?$/.exec(share);
    if (!owner || !of) return void errors.push(`${at} the owner or the owned business is empty.`);
    if (!m) return void errors.push(`${at} "${share}" is not a percentage with at most two decimals.`);
    const bps = Math.round(Number(m[1]) * 100);
    if (bps <= 0 || bps > 10_000) return void errors.push(`${at} ${share} must be above 0 and at most 100.`);
    if (kindText && !kind) return void errors.push(`${at} "${kindText}" is not one of ${KINDS.join(", ")}.`);
    read.push({ line: i + 1, owner, of, bps, kind });
  });
  if (!read.length && !errors.length) errors.push("Paste at least one line.");

  const kindOf = (name: string): Kind => {
    const known = app.parties.find((p) => sameName(p.name, name));
    if (known && known.kind !== "person") return known.kind;
    const said = read.find((r) => r.kind && sameName(r.owner, name))?.kind;
    if (said) return said;
    if (!known && /\btrust$/i.test(name)) return "trust";
    return read.some((r) => sameName(r.of, name)) || (!known && ENTITY.test(name)) ? "company" : "person";
  };
  for (const r of read)
    if (!sameName(r.of, app.business.legalName) && !read.some((x) => sameName(x.owner, r.of)))
      errors.push(`Line ${r.line}: ${r.of} is neither ${app.business.legalName} nor one of its owners in this table.`);
  errors.sort((a, b) => (parseInt(a.slice(5)) || 0) - (parseInt(b.slice(5)) || 0));
  return { rows: read.map((r) => ({ owner: r.owner, kind: kindOf(r.owner), of: r.of, bps: r.bps })), errors };
}

/** The current table in the same form, as a starting point for the paste box. */
export function toCapTable(app: Application, nameOf: (id: string) => string): string {
  const quote = (v: string) => (/[",\t]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v);
  return ["Owner,Owns part of,Percent", ...app.holdings.map((h) => `${quote(nameOf(h.owner))},${quote(nameOf(h.of))},${h.bps / 100}`)].join("\n");
}
