import { parseCsv, toCsv, toRows, type Row } from "./csv";

export const COLUMNS = {
  contracts: ["contract_no", "party_no", "party_name", "title", "intent", "status", "start_date", "end_date", "currency", "base_amount", "changed_clauses"],
  contract_lines: ["contract_no", "line", "item", "uom", "price"],
  amendments: ["contract_no", "amendment_no", "status", "signed_on", "amount_change", "new_end_date"],
  agreements: ["agreement_no", "type", "party_no", "title", "start_date", "end_date", "currency", "amount_limit", "released_amount", "contract_ref"],
  agreement_lines: ["agreement_no", "line", "item", "uom", "price"],
  open_orders: ["order_no", "line", "party_no", "agreement_no", "agreement_line", "item", "uom", "price", "ordered", "received", "billed"],
  suppliers: ["party_no", "name", "tax_id", "fusion_supplier", "fusion_site"],
  target_sites: ["fusion_supplier", "site", "purchasing"],
  units: ["fusion_unit", "old_codes"],
} as const;
export type FileName = keyof typeof COLUMNS;
export const FILE_NAMES = Object.keys(COLUMNS) as FileName[];
export const MAX_CHARS = 2_000_000;

/** Money is held in whole cents. */
export type Line = { no: string; item: string; uom: string; price: number };
export type Contract = {
  no: string; party: string; partyName: string; title: string; intent: "BUY" | "SELL";
  status: "SIGNED" | "DRAFT" | "TERMINATED" | "EXPIRED"; start: string; end: string; currency: string;
  amount: number; changedClauses: number; lines: Line[]; amendments: Amendment[];
};
export type Amendment = { no: string; signed: boolean; change: number; newEnd: string };
export type Agreement = {
  no: string; type: "BLANKET" | "CONTRACT"; party: string; title: string; start: string; end: string;
  currency: string; limit: number; released: number; contract: string; lines: Line[];
};
export type OrderLine = {
  order: string; no: string; party: string; agreement: string; agreementLine: string; item: string; uom: string;
  price: number; ordered: number; received: number; billed: number;
};
export type Supplier = { no: string; name: string; taxId: string; fusionSupplier: string; fusionSite: string };
export type Data = {
  contracts: Contract[]; agreements: Agreement[]; orders: OrderLine[]; suppliers: Map<string, Supplier>;
  sites: { supplier: string; site: string; purchasing: boolean }[]; units: Map<string, string>; unitNames: string[];
  currency: string;
};
export type Problem = { file: FileName; row: number; message: string };

export const worth = (quantity: number, price: number) => Math.round(quantity * price * 100);
/** Services can be invoiced before they are received, so both count as done. */
export const openQuantity = (o: OrderLine) => Math.max(o.ordered - Math.max(o.received, o.billed), 0);
export const openValue = (o: OrderLine) => worth(openQuantity(o), o.price);
export const uninvoicedValue = (o: OrderLine) => worth(Math.max(o.received - o.billed, 0), o.price);

export function readFiles(files: Record<FileName, string>): { data: Data | null; problems: Problem[] } {
  const problems: Problem[] = [];
  const bad = (file: FileName, row: number, message: string) => {
    problems.push({ file, row, message: message.length > 200 ? `${message.slice(0, 200)}…` : message });
  };

  const table = (file: FileName): { r: Row; n: number }[] => {
    if (files[file].length > MAX_CHARS) { bad(file, 1, "The file is larger than 2 MB"); return []; }
    const cells = parseCsv(files[file]);
    if (typeof cells === "string") { bad(file, 1, cells); return []; }
    if (!cells.length) { bad(file, 1, "The file is empty. It needs at least its header row"); return []; }
    const head = cells[0].map((h) => h.trim());
    const missing = COLUMNS[file].filter((c) => !head.includes(c));
    if (missing.length) { bad(file, 1, `Missing column ${missing.join(", ")}`); return []; }
    return toRows(cells).map((r, i) => ({ r, n: i + 2 }));
  };
  const number = (file: FileName, n: number, r: Row, col: string, negative = false): number => {
    const text = r[col].replace(/,(?=\d{3}(\D|$))/g, "");
    if (!/^-?\d+(\.\d+)?$/.test(text) || (!negative && text.startsWith("-")) || Number(text) > 1e11) {
      bad(file, n, `${col} "${r[col]}" is not ${/amount/.test(col) ? "an amount" : "a number"}`);
      return 0;
    }
    return Number(text);
  };
  const cents = (file: FileName, n: number, r: Row, col: string, negative = false) => Math.round(number(file, n, r, col, negative) * 100);
  const date = (file: FileName, n: number, r: Row, col: string): string => {
    const d = new Date(`${r[col]}T00:00:00Z`);
    if (!/^\d{4}-\d\d-\d\d$/.test(r[col]) || Number.isNaN(d.getTime()) || d.toISOString().slice(0, 10) !== r[col])
      bad(file, n, `${col} "${r[col]}" is not a date like 2027-03-31`);
    return r[col];
  };
  const oneOf = <T extends string>(file: FileName, n: number, r: Row, col: string, values: readonly T[]): T => {
    const v = r[col].toUpperCase() as T;
    if (!values.includes(v)) bad(file, n, `${col} "${r[col]}" must be ${values.join(" or ")}`);
    return v;
  };
  const unique = (file: FileName, col: string, rows: { r: Row; n: number }[], key = (r: Row) => r[col]) => {
    const seen = new Set<string>();
    for (const { r, n } of rows) {
      if (!r[col]) bad(file, n, `${col} is empty`);
      else if (seen.has(key(r))) bad(file, n, `${key(r)} appears twice`);
      seen.add(key(r));
    }
  };
  const order = (file: FileName, n: number, start: string, end: string) => {
    if (start > end) bad(file, n, "end_date is before start_date");
  };

  const t = Object.fromEntries(FILE_NAMES.map((f) => [f, table(f)])) as Record<FileName, { r: Row; n: number }[]>;
  // A file that cannot be read at all would make every row that points to it look wrong too.
  if (problems.length) return { data: null, problems };
  unique("contracts", "contract_no", t.contracts);
  unique("agreements", "agreement_no", t.agreements);
  unique("suppliers", "party_no", t.suppliers);
  unique("contract_lines", "line", t.contract_lines, (r) => `${r.contract_no} line ${r.line}`);
  unique("agreement_lines", "line", t.agreement_lines, (r) => `${r.agreement_no} line ${r.line}`);
  unique("open_orders", "line", t.open_orders, (r) => `${r.order_no} line ${r.line}`);
  unique("amendments", "amendment_no", t.amendments, (r) => `${r.contract_no} amendment ${r.amendment_no}`);

  unique("units", "fusion_unit", t.units);

  // The units file separates old codes by "|", so such a code could never be mapped.
  const unit = (file: FileName, r: Row, n: number) => {
    if (!r.uom) bad(file, n, "uom is empty");
    else if (r.uom.includes("|")) bad(file, n, `uom "${r.uom}" must not contain |`);
    return r.uom;
  };
  const line = (file: FileName, r: Row, n: number): Line => ({ no: r.line, item: r.item, uom: unit(file, r, n), price: number(file, n, r, "price") });

  const contracts = t.contracts.map(({ r, n }): Contract => {
    const start = date("contracts", n, r, "start_date"), end = date("contracts", n, r, "end_date");
    order("contracts", n, start, end);
    return {
      no: r.contract_no, party: r.party_no, partyName: r.party_name, title: r.title,
      intent: oneOf("contracts", n, r, "intent", ["BUY", "SELL"]),
      status: oneOf("contracts", n, r, "status", ["SIGNED", "DRAFT", "TERMINATED", "EXPIRED"]), start, end,
      currency: r.currency, amount: cents("contracts", n, r, "base_amount"),
      changedClauses: number("contracts", n, r, "changed_clauses"), lines: [], amendments: [],
    };
  });
  const contractByNo = new Map(contracts.map((c) => [c.no, c]));
  for (const { r, n } of t.contract_lines) {
    const c = contractByNo.get(r.contract_no);
    if (c) c.lines.push(line("contract_lines", r, n));
    else bad("contract_lines", n, `contract ${r.contract_no} is not in contracts`);
  }
  for (const { r, n } of t.amendments) {
    const c = contractByNo.get(r.contract_no);
    if (!c) { bad("amendments", n, `contract ${r.contract_no} is not in contracts`); continue; }
    const signed = oneOf("amendments", n, r, "status", ["SIGNED", "PENDING"]) === "SIGNED";
    if (signed) date("amendments", n, r, "signed_on");
    c.amendments.push({ no: r.amendment_no, signed, change: cents("amendments", n, r, "amount_change", true),
      newEnd: r.new_end_date ? date("amendments", n, r, "new_end_date") : "" });
  }

  const agreements = t.agreements.map(({ r, n }): Agreement => {
    const start = date("agreements", n, r, "start_date"), end = date("agreements", n, r, "end_date");
    order("agreements", n, start, end);
    if (r.contract_ref && !contractByNo.has(r.contract_ref)) bad("agreements", n, `contract ${r.contract_ref} is not in contracts`);
    // A contract without an agreement loads under its own number, so the second document would look "already there".
    if (contractByNo.has(r.agreement_no) && r.contract_ref !== r.agreement_no)
      bad("agreements", n, `${r.agreement_no} is also the number of a contract. Give one of them a prefix`);
    if (contractByNo.get(r.contract_ref)?.intent === "SELL") bad("agreements", n, `contract ${r.contract_ref} is a customer contract`);
    return {
      no: r.agreement_no, type: oneOf("agreements", n, r, "type", ["BLANKET", "CONTRACT"]), party: r.party_no, title: r.title,
      start, end, currency: r.currency, limit: cents("agreements", n, r, "amount_limit"),
      released: cents("agreements", n, r, "released_amount"), contract: r.contract_ref, lines: [],
    };
  });
  const agreementByNo = new Map(agreements.map((a) => [a.no, a]));
  for (const { r, n } of t.agreement_lines) {
    const a = agreementByNo.get(r.agreement_no);
    if (a) a.lines.push(line("agreement_lines", r, n));
    else bad("agreement_lines", n, `agreement ${r.agreement_no} is not in agreements`);
  }

  const agreementOf = new Map<string, string>();
  const ordered = new Map<string, number>();
  const orders = t.open_orders.map(({ r, n }): OrderLine => {
    const a = agreementByNo.get(r.agreement_no);
    if (r.agreement_no && !a) bad("open_orders", n, `agreement ${r.agreement_no} is not in agreements`);
    if (a?.type === "BLANKET" && !a.lines.some((l) => l.no === r.agreement_line))
      bad("open_orders", n, `agreement ${a.no} has no line "${r.agreement_line}"`);
    if (!r.agreement_no && (agreementByNo.has(r.order_no) || contractByNo.has(r.order_no)))
      bad("open_orders", n, `${r.order_no} is also the number of a contract or agreement. Give one of them a prefix`);
    if ((agreementOf.get(r.order_no) ?? r.agreement_no) !== r.agreement_no)
      bad("open_orders", n, `order ${r.order_no} draws on two agreements. Split it before cutover`);
    agreementOf.set(r.order_no, r.agreement_no);
    const o = {
      order: r.order_no, no: r.line, party: r.party_no, agreement: r.agreement_no, agreementLine: r.agreement_line,
      item: r.item, uom: unit("open_orders", r, n), price: number("open_orders", n, r, "price"), ordered: number("open_orders", n, r, "ordered"),
      received: number("open_orders", n, r, "received"), billed: number("open_orders", n, r, "billed"),
    };
    if (a) ordered.set(a.no, (ordered.get(a.no) ?? 0) + worth(o.ordered, o.price));
    return o;
  });
  t.agreements.forEach(({ n }, i) => {
    if ((ordered.get(agreements[i].no) ?? 0) > agreements[i].released)
      bad("agreements", n, `released_amount is less than the open orders on ${agreements[i].no}`);
  });

  const units = new Map<string, string>();
  const unitNames = t.units.map(({ r, n }) => {
    for (const code of r.old_codes.split("|").map((c) => c.trim()).filter(Boolean)) {
      if (units.has(code)) bad("units", n, `old code ${code} appears twice`);
      units.set(code, r.fusion_unit);
    }
    return r.fusion_unit;
  });

  const currencies = [...new Set([...t.contracts, ...t.agreements].map(({ r }) => r.currency))];
  if (currencies.length > 1) bad("contracts", 1, `Load one currency at a time. Found ${currencies.join(", ")}`);
  else if (currencies.length && !/^[A-Z]{3}$/.test(currencies[0])) bad("contracts", 1, `currency "${currencies[0]}" is not a code like USD`);

  const data: Data = {
    contracts, agreements, orders, units, unitNames, currency: currencies[0] ?? "USD",
    suppliers: new Map(t.suppliers.map(({ r }) => [r.party_no, { no: r.party_no, name: r.name, taxId: r.tax_id,
      fusionSupplier: r.fusion_supplier, fusionSite: r.fusion_site }])),
    sites: t.target_sites.map(({ r, n }) => ({ supplier: r.fusion_supplier, site: r.site,
      purchasing: oneOf("target_sites", n, r, "purchasing", ["Y", "N"]) === "Y" })),
  };
  return { data: problems.length ? null : data, problems };
}

function edit(files: Record<FileName, string>, file: FileName, change: (r: Row) => void) {
  const cells = parseCsv(files[file]);
  if (typeof cells === "string") return files;
  const rows = toRows(cells);
  rows.forEach(change);
  const head = cells[0].map((h) => h.trim());
  return { ...files, [file]: toCsv(head, rows.map((r) => head.map((h) => r[h]))) };
}

export const addUnitCode = (files: Record<FileName, string>, unit: string, code: string) =>
  edit(files, "units", (r) => { if (r.fusion_unit === unit) r.old_codes = [r.old_codes, code].filter(Boolean).join("|"); });

export const setSite = (files: Record<FileName, string>, party: string, site: string) =>
  edit(files, "suppliers", (r) => { if (r.party_no === party) r.fusion_site = site; });
