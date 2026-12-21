import { createHmac } from "crypto";
import type { Customer, Listing } from "./types";
import { pyRound } from "./pyfmt";

const SALT = process.env.LINK_SALT ?? "demo-shared-secret";
const BITS = 512;
const HASHES = 4;

const FIRST: [string, string | null][] = [
  ["Robert", "bob"], ["Elizabeth", "liz"], ["William", "bill"], ["Katherine", "kate"], ["James", "jim"], ["Margaret", "peggy"],
  ["Richard", "dick"], ["Jennifer", "jen"], ["Michael", "mike"], ["Patricia", "pat"], ["Thomas", "tom"], ["Susan", "sue"],
  ["Daniel", "dan"], ["Rebecca", "becky"], ["Joseph", "joe"], ["Deborah", "debbie"], ["Anthony", "tony"], ["Alexandra", "alex"],
  ["Steven", "steve"], ["Nicole", "nikki"],
];
const NICK = new Map(FIRST.flatMap(([f, n]) => (n ? [[n, f.toLowerCase()] as [string, string]] : [])));
const ABBR: Record<string, string> = { street: "st", avenue: "ave", road: "rd", drive: "dr" };

export interface Tokens extends Listing {
  email: string | null;
  phone: string | null;
  dob: string[];
  first: bigint;
  last: bigint;
  addr: bigint;
  lastBlocks: string[];
}

const mac = (data: string) => createHmac("sha256", SALT).update(data);
const h = (label: string, value: string) => mac(`${label}|${value}`).digest("hex").slice(0, 24);

function bloom(label: string, text: string): bigint {
  const t = Array.from(`_${text}_`);
  let out = 0n;
  for (let i = 0; i < t.length - 1; i++) {
    const d = mac(`${label}|${t[i]}${t[i + 1]}`).digest();
    for (let k = 0; k < HASHES; k++) out |= 1n << BigInt(d.readUInt16BE(2 * k) % BITS);
  }
  return out;
}

export function bitCount(x: bigint): number {
  let n = 0;
  for (; x; x >>= 1n) n += Number(x & 1n);
  return n;
}

export function dice(a: bigint, b: bigint): number {
  const pa = bitCount(a), pb = bitCount(b);
  return pa + pb ? (2 * bitCount(a & b)) / (pa + pb) : 0;
}

export const diceRounded = (a: bigint, b: bigint) => pyRound(dice(a, b), 3);

export function normEmail(e: string): string {
  const s = e.trim().toLowerCase();
  const at = s.indexOf("@");
  if (at < 0) return "";
  let user = s.slice(0, at).split("+")[0];
  const dom = s.slice(at + 1);
  if (dom === "gmail.com" || dom === "googlemail.com") user = user.replaceAll(".", "");
  return `${user}@${dom}`;
}

export function normPhone(p: string): string {
  const d = p.replace(/\D/g, "");
  return d.length >= 10 ? d.slice(-10) : "";
}

export function normFirst(f: string): string {
  const s = f.toLowerCase().replace(/[^a-z]/g, "");
  return NICK.get(s) ?? s;
}

export function normAddr(a: string): string {
  const words = a.toLowerCase().replace(/[^a-z0-9 ]/g, " ").split(/\s+/).filter(Boolean);
  return words.map((w) => ABBR[w] ?? w).join(" ");
}

export function dobVariants(d: string): string[] {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(d || "")) return [];
  const [y, m, dd] = d.split("-");
  const out = [d];
  if (Number(dd) <= 12) out.push(`${y}-${dd}-${m}`);
  return [...new Set(out)].map((v) => h("dob", v));
}

const maskName = (s: string) => (s ? s.slice(0, 1) + "*".repeat(Math.max(s.length - 1, 1)) : "-");
const maskEmail = (e: string) => (e.includes("@") ? `${e.slice(0, 1)}***@${e.split("@")[1]}` : "-");
const maskPhone = (p: string) => {
  const d = normPhone(p);
  return d ? `***-***-${d.slice(-2)}` : "-";
};

export function tokenize(r: Customer): Tokens {
  const email = normEmail(r.email), phone = normPhone(r.phone);
  const last = r.last.toLowerCase().replace(/[^a-z]/g, "");
  const first = normFirst(r.first);
  const blocks = last.length >= 3 ? [...new Set([h("lb", last.slice(0, 3)), h("lb", last.slice(-3))])] : [];
  return {
    id: r.id, source: r.source,
    email: email ? h("email", email) : null,
    phone: phone ? h("phone", phone) : null,
    dob: dobVariants(r.dob),
    first: bloom("first", first), last: bloom("last", last),
    addr: r.address ? bloom("addr", normAddr(r.address)) : 0n,
    lastBlocks: blocks,
    mask: {
      name: `${maskName(r.first)} ${maskName(r.last)}`, email: maskEmail(r.email), phone: maskPhone(r.phone),
      dob: r.dob ? `${r.dob.slice(0, 4)}-**-**` : "-",
      address: r.address ? r.address.split(",").at(-1)!.trim() : "-",
    },
  };
}
