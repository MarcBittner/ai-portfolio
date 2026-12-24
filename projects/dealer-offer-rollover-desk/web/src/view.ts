import type { Dealer, Desk, Row } from "./types";

export const money = (n: number | null | undefined) => (n == null ? "" : "$" + n.toLocaleString("en-US"));
export const count = (n: number, one: string, many = one + "s") => `${n.toLocaleString("en-US")} ${n === 1 ? one : many}`;

export const FILTERS = [
  { id: "low", name: "Too low", test: (r: Row) => r.error === "TooLow" && r.state !== "Gone" },
  { id: "held", name: "On hold", test: (r: Row) => r.state === "Held" },
  { id: "high", name: "Too high", test: (r: Row) => r.error === "TooHigh" && r.state === "Ready" },
  { id: "print", name: "Fine print", test: (r: Row) => r.error === "FinePrint" && r.state === "Ready" },
  { id: "new", name: "Not shown yet", test: (r: Row) => r.error === "NotShown" && r.state === "Ready" },
  { id: "gone", name: "Sold, still shown", test: (r: Row) => r.state === "Gone" },
  { id: "right", name: "Right", test: (r: Row) => r.state === "Right" },
] as const;
export type FilterId = (typeof FILTERS)[number]["id"];

export function list(rows: Row[], filter: FilterId, dealer: string) {
  const test = FILTERS.find((f) => f.id === filter)!.test;
  return rows
    .filter((r) => test(r) && (!dealer || r.dealer === dealer))
    .sort((a, b) => b.loss - a.loss || a.dealer.localeCompare(b.dealer) || a.stock.localeCompare(b.stock));
}

/** Opens on what costs money first, and on the next open question when that is settled. */
export const firstFilter = (rows: Row[]): FilterId => FILTERS.find((f) => rows.some(f.test))?.id ?? "right";

export const unconfirmed = (d: Desk) => new Set(d.rows.filter((r) => r.job === "unconfirmed").map((r) => r.dealer));
export const busy = (d: Desk) => d.rows.some((r) => r.job === "queued" || r.job === "sending");

export const TABS = ["Offers", "Factory bulletin", "Dealer feeds", "History"] as const;
export type Tab = (typeof TABS)[number];
export type At = { dealer: string; stock: string };
const slug = (t: Tab) => t.toLowerCase().replace(" ", "-");

/** The tab and the open vehicle live in the address, so Back and reload work. */
export const place = (tab: Tab, open?: At | null) => (open ? `#offer/${encodeURIComponent(open.dealer)}/${encodeURIComponent(open.stock)}` : `#${slug(tab)}`);
export function placeOf(hash: string): { tab: Tab; open: At | null } {
  const [first, dealer, stock] = hash.replace(/^#/, "").split("/");
  try {
    if (first === "offer" && dealer && stock) return { tab: "Offers", open: { dealer: decodeURIComponent(dealer), stock: decodeURIComponent(stock) } };
  } catch { /* a damaged address opens the first tab */ }
  return { tab: TABS.find((t) => slug(t) === first) ?? "Offers", open: null };
}

/** The server takes the largest of three gaps; this says which one it was. */
export function costLine(r: Row, d: Pick<Desk, "financeTerm" | "leaseTerm">) {
  if (!r.loss) return "";
  const gap = (k: "price" | "finance" | "lease") => (r.next?.[k] ?? 0) - (r.live?.[k] ?? 0);
  if (gap("price") === r.loss) return `The price is ${money(r.loss)} too low.`;
  const [k, n] = gap("finance") * d.financeTerm === r.loss ? ["finance", d.financeTerm] as const : ["lease", d.leaseTerm] as const;
  return `${money(gap(k))} a month × ${n} payments = ${money(r.loss)}.`;
}

/** The programs a fine print names as its basis. */
export const cited = (terms: string | undefined) => /Programs (.+?)\. Ends /.exec(terms ?? "")?.[1].split(", ") ?? [];

/** The same choice the server makes, so the button says what will be sent. */
export function publishable(d: Desk, takeDown: boolean, dealer: string) {
  const open = unconfirmed(d);
  return d.rows.filter((r) => (!dealer || r.dealer === dealer) && !r.job && !open.has(r.dealer) && (r.state === "Ready" || r.state === "Gone" || (takeDown && r.takeDown)));
}

export const siteDown = (x: Dealer) => x.lastResult.startsWith("Site is down");

export function dealerLine(d: Desk, x: Dealer) {
  const rows = d.rows.filter((r) => r.dealer === x.id);
  const sending = rows.filter((r) => r.job === "queued" || r.job === "sending").length;
  const open = rows.filter((r) => r.job === "unconfirmed").length;
  return {
    low: rows.filter(FILTERS[0].test).length,
    held: rows.filter(FILTERS[1].test).length,
    site: sending ? `Sending ${sending}` : open ? `${open} unconfirmed` : siteDown(x) ? "Refused, site down"
      : !rows.every((r) => r.state === "Right" || r.state === "Held") ? "Out of date" : rows.some((r) => r.state === "Held") ? "Only holds left" : "Up to date",
    tone: sending ? "busy" : open || siteDown(x) ? "bad" : rows.every((r) => r.state === "Right") ? "good" : "old",
  };
}

export function headline(d: Desk) {
  const low = d.rows.filter(FILTERS[0].test);
  const held = d.rows.filter(FILTERS[1].test).length;
  const big = d.rows.filter((r) => r.state === "Held" && r.error !== "TooLow" && r.holds.some((h) => h.code === "BigMove")).length;
  const loss = low.reduce((n, r) => n + r.loss, 0);
  if (low.length)
    return {
      tone: "bad", title: `${count(low.length, "vehicle")} on your dealers' sites ${low.length === 1 ? "is" : "are"} advertised too low.`,
      text: (loss ? `Held to these numbers, the dealers would be ${money(loss)} short over the full loan or lease terms. ` : "") +
        (big ? `On ${big} more, revision ${d.revision} itself looks like a typing error: a number would move by over 20%. Those wait for you.` : held ? `${count(held, "offer")} on hold.` : ""),
    };
  const rest = d.rows.filter((r) => r.state === "Ready" || r.state === "Gone").length;
  if (rest) return { tone: "old", title: `No live number is too low. ${count(rest, "site update")} still to publish.`, text: held ? `${count(held, "offer")} on hold.` : "" };
  return { tone: held ? "old" : "good", title: held ? `Every live number is backed by revision ${d.revision}, apart from ${count(held, "hold")}.` : `Every dealer site matches revision ${d.revision}.`, text: held ? "Each hold needs a correction or a decision." : "" };
}
