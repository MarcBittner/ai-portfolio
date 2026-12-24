import type { Table } from "./csv";
import { parseWhen, showDay } from "./dates";

export interface Person {
  id: string; name: string; title: string; emails: string[]; names: string[];
  left: boolean; lastDay: number | null; involuntary: boolean; ticket: string; ticketClosed: boolean;
}
export const NOBODY = "@nobody";

const nameKey = (s: string) =>
  s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().split(/[^\p{L}\p{N}]+/u).filter(Boolean).sort().join(" ");
const local = (s: string) => s.split("@")[0].toLowerCase();

export function readPeople(t: Table, takenAt: number): { people: Person[]; problems: string[] } {
  const problems: string[] = [];
  const people = t.rows.map((r) => {
    const legal = `${r["legal first name"]} ${r["last name"]}`.trim();
    const name = r["preferred first name"] ? `${r["preferred first name"]} ${r["last name"]}` : legal;
    const gone = /^(terminated|left|inactive|former)$/i.test(r["status"]);
    let lastDay = parseWhen(r["last day"], "end");
    if (r["last day"] && lastDay === null) problems.push(`${name}: the desk cannot read the last day "${r["last day"]}". Write it as 2026-11-06 17:00.`);
    if (gone && !r["last day"]) problems.push(`${name} is marked ${r["status"]} but has no last day.`);
    // Without a readable last day only exports newer than the staff list can count as proof.
    if (lastDay === null && (gone || r["last day"])) lastDay = takenAt;
    return {
      id: r["employee id"], name, title: r["job title"] ?? "",
      emails: [r["work email"], r["personal email"] ?? "", r["previous email"] ?? ""].map((e) => e.toLowerCase()).filter(Boolean),
      names: [...new Set([nameKey(legal), nameKey(name)])], left: gone, lastDay,
      involuntary: /^involuntary/i.test(r["leave type"] ?? ""), ticket: r["ticket"] ?? "", ticketClosed: /^(closed|resolved|done)$/i.test(r["ticket status"] ?? ""),
    };
  });
  return { people, problems };
}

export const staying = (p: Person) => p.lastDay === null;
export const leavingNote = (p: Person) => `${p.name} leaves on ${showDay(p.lastDay!)}`;

export class Directory {
  private byEmail = new Map<string, Person[]>();
  private byName = new Map<string, Person[]>();
  private byLocal = new Map<string, Person[]>();
  readonly byId = new Map<string, Person>();
  constructor(readonly people: Person[]) {
    const add = (m: Map<string, Person[]>, k: string, p: Person) => m.set(k, [...(m.get(k) ?? []), p]);
    for (const p of people) {
      this.byId.set(p.id, p);
      for (const e of p.emails) add(this.byEmail, e, p);
      for (const n of p.names) add(this.byName, n, p);
      if (p.emails[0]) add(this.byLocal, local(p.emails[0]), p);
    }
  }
  /** One owner when an address fits; otherwise everyone whose name or user name fits. */
  owner(emails: string[], name: string, login: string): { person?: Person; candidates: Person[] } {
    for (const e of emails) {
      const hit = this.byEmail.get(e.toLowerCase());
      if (hit) return { person: hit.find(staying) ?? [...hit].sort((a, b) => b.lastDay! - a.lastDay!)[0], candidates: [] };
    }
    const found = new Set([...(this.byName.get(nameKey(name)) ?? []), ...(this.byLocal.get(local(login)) ?? [])]);
    const candidates = [...found];
    if (candidates.length === 1 && staying(candidates[0])) return { person: candidates[0], candidates: [] };
    return { candidates };
  }
}
