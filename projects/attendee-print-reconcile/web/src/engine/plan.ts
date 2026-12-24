import { samePerson, type Identity } from "./match";
import { DAY, norm, normCompany, parseName, say } from "./text";
import type { Answers, Badge, BadgeText, ClientRow, Evidence, Person, Plan, Question, Reg, Rules, Table } from "./types";

export interface Inputs {
  registration: Reg[];
  client: ClientRow[];
  printed: Badge[];
  unreadable: { registration: number; printed: number };
  answers: Answers;
  rules: Rules;
}

const full = (p: { first: string; last: string }) => `${p.first} ${p.last}`.trim();
const listed = (rows: number[]) => (rows.length === 1 ? `row ${rows[0]}` : `rows ${rows.slice(0, -1).join(", ")} and ${rows[rows.length - 1]}`);
const newest = (a: Reg, b: Reg) => (b.registered ?? 0) - (a.registered ?? 0) || b.row - a.row;

export function badgeName(r: Reg): string {
  const shown = r.shown || r.first;
  return norm(shown).includes(norm(r.last)) && r.last ? shown : `${shown} ${r.last}`.trim();
}

/** A cancellation within a day of the new registration is tidying up. Later, or without dates, it is a question. */
function cancelledLater(out: Reg, live: Reg): boolean {
  if (out.changed === null || live.registered === null) return true;
  return out.changed > live.registered + DAY && out.changed > (live.changed ?? live.registered);
}

const regFacts = (r: Reg): Evidence => ({
  source: `Registration export, row ${r.row}`,
  facts: [["Name", full(r)], ["Title", r.title], ["Company", r.company], ["Email", r.email], ["Status", r.status], ["Registered", say(r.registered)],
    ...(r.changed !== null && r.changed !== r.registered ? ([["Last modified", say(r.changed)]] as [string, string][]) : [])],
});
const clientFacts = (c: ClientRow): Evidence => ({
  source: `Client's list, row ${c.row}`,
  facts: [["Name", full(c)], ["Title", c.title], ["Company", c.company], ["Email", c.email], ["Role", c.role]],
});
const badgeFacts = (b: Badge): Evidence => ({ source: `Printed badge ${b.no}`, facts: [["Name", b.name], ["Title", b.title], ["Company", b.company], ["Type", b.type]] });

/** Guests without a registration get a number of their own, so that their badge is recognised in the next run. */
function listNumber(c: ClientRow): string {
  let h = 0;
  for (const ch of c.id) h = (h * 31 + ch.charCodeAt(0)) % 1_679_616;
  return `LIST-${h.toString(36).toUpperCase().padStart(4, "0")}`;
}

/** Rows by a key, so that a large file is not searched from top to bottom for each guest. */
function indexBy<T>(rows: T[], keysOf: (row: T) => string[]): (key: string) => T[] {
  const index = new Map<string, T[]>();
  for (const r of rows)
    for (const k of new Set(keysOf(r))) {
      const at = index.get(k);
      if (at) at.push(r);
      else index.set(k, [r]);
    }
  return (key) => index.get(key) ?? [];
}

interface Group {
  regs: Reg[];
  client: ClientRow | null;
  badges: Badge[];
  open: string[];
  joined: string;
}

/** Joins rows of one person. Returns the groups and the pairs that need a person's answer. */
function groupRows(regs: Reg[], answers: Answers): { groups: Group[]; pairs: { a: Reg; b: Reg; why: string; id: string }[] } {
  const parent = regs.map((_, i) => i);
  const members = regs.map((_, i) => [i]);
  const why = new Map<number, string>();
  const root = (i: number): number => (parent[i] === i ? i : (parent[i] = root(parent[i])));
  const index = new Map<string, number[]>();
  regs.forEach((r, i) => {
    const keys = [`e:${r.email.toLowerCase()}`, `l:${norm(r.last)}`, `c:${normCompany(r.company)}|${norm(r.last)[0] ?? ""}`, `i:${r.id}`];
    for (const k of keys)
      if (k !== "e:") {
        const at = index.get(k);
        if (at) at.push(i);
        else index.set(k, [i]);
      }
  });
  const seen = new Set<number>(), same: [number, number, string][] = [], ask: [number, number, string][] = [];
  for (const list of index.values())
    for (let x = 0; x < list.length; x++)
      for (let y = x + 1; y < list.length; y++) {
        const [i, j] = [list[x], list[y]], pair = i * regs.length + j;
        if (seen.has(pair)) continue;
        seen.add(pair);
        const v = regs[i].id === regs[j].id ? { is: "same", why: "same confirmation number" } : samePerson(regs[i], regs[j]);
        if (v.is === "same") same.push([i, j, v.why]);
        else if (v.is === "ask") ask.push([i, j, v.why]);
      }
  const idOf = (i: number, j: number) => "same:" + [regs[i].id, regs[j].id].sort().join("|");
  const apart = ask.filter(([i, j]) => answers[idOf(i, j)] === "two");
  const keptApart = (a: number, b: number) =>
    apart.some(([i, j]) => (root(i) === a && root(j) === b) || (root(i) === b && root(j) === a));
  const join = (i: number, j: number, reason: string) => {
    const [a, b] = [root(i), root(j)];
    if (a === b || keptApart(a, b)) return;
    parent[b] = a;
    members[a].push(...members[b]);
    why.set(a, why.get(a) ?? reason);
  };
  const byRow = (a: [number, number, string], b: [number, number, string]) => a[0] - b[0] || a[1] - b[1];
  same.sort(byRow).forEach((s) => join(...s));
  ask.sort(byRow).filter(([i, j]) => answers[idOf(i, j)] === "same").forEach(([i, j]) => join(i, j, "you said they are one person"));

  const pairs: { a: Reg; b: Reg; why: string; id: string }[] = [], done = new Set<string>();
  for (const [i, j, reason] of ask) {
    const [a, b] = [root(i), root(j)].sort((x, y) => x - y);
    if (a === b || done.has(`${a}|${b}`) || keptApart(a, b)) continue;
    if (!matters(members[a].map((m) => regs[m]), members[b].map((m) => regs[m]))) continue;
    done.add(`${a}|${b}`);
    pairs.push({ a: regs[i], b: regs[j], why: reason, id: idOf(i, j) });
  }
  const groups = regs.flatMap((_, i) =>
    root(i) === i ? [{ regs: members[i].map((m) => regs[m]).sort(newest), client: null, badges: [], open: [], joined: why.get(i) ?? "" }] : [],
  );
  return { groups, pairs };
}

/** Two rows are only worth a question when the answer can change who gets a badge. */
function matters(a: Reg[], b: Reg[]): boolean {
  const live = (g: Reg[]) => g.filter((r) => r.state === "live" || r.state === "unknown").sort(newest)[0];
  const [x, y] = [live(a), live(b)];
  if (x && y) return true;
  if (!x && !y) return false;
  const [on, rest] = x ? [x, b] : [y, a];
  return rest.some((r) => r.state === "out" && cancelledLater(r, on));
}

function fits(c: ClientRow, g: Group): "sure" | "maybe" | "no" {
  let best: "sure" | "maybe" | "no" = "no";
  for (const r of g.regs) {
    const v = samePerson(c as Identity, r);
    const sameName = v.why === "same name, another company" || v.is === "same";
    const sameCompany = !!normCompany(c.company) && normCompany(c.company) === normCompany(r.company);
    if (v.is === "same" || (v.is === "ask" && sameCompany && samePerson({ ...c, title: "x" }, { ...r, title: "x" }).is === "same")) return "sure";
    if (v.is === "ask" || sameName) best = "maybe";
  }
  return best;
}

export function reconcile({ registration, client, printed, unreadable, answers, rules }: Inputs): Plan {
  const { groups, pairs } = groupRows(registration, answers);
  const questions: Question[] = [], answered: Question[] = [];
  const ask = (q: Question): string | undefined => {
    const a = q.options.some((o) => o.value === answers[q.id]) ? answers[q.id] : undefined;
    if (a) answered.push({ ...q, answer: a });
    else questions.push(q);
    return a;
  };
  const owner = new Map(groups.flatMap((g) => g.regs.map((r) => [r, g] as const)));
  const groupOf = (r: Reg) => owner.get(r)!;

  for (const { a, b, why, id } of pairs) {
    ask({
      id, why,
      title: norm(full(a)) === norm(full(b)) ? `Is ${full(a)} one person or two?` : `Are ${full(a)} and ${full(b)} one person?`,
      toClient: norm(full(a)) === norm(full(b))
        ? `${full(a)} is registered twice: ${describe(a)}, and ${describe(b)}. Is this one person or two?`
        : `${full(a)} (${describe(a)}) and ${full(b)} (${describe(b)}): is this one person, and which name goes on the badge?`,
      evidence: [regFacts(a), regFacts(b)],
      options: [{ value: "same", label: "One person" }, { value: "two", label: "Two people" }],
    });
    groupOf(a).open.push(id);
    groupOf(b).open.push(id);
  }
  // Answered pairs stay on show, so that an answer can be taken back.
  for (const [id, value] of Object.entries(answers)) {
    if (!id.startsWith("same:")) continue;
    const [a, b] = id.slice(5).split("|").map((x) => registration.find((r) => r.id === x));
    if (a && b)
      answered.push({ id, why: "", title: `${full(a)}${norm(full(a)) === norm(full(b)) ? "" : ` and ${full(b)}`}`, toClient: "", evidence: [], answer: value,
        options: [{ value: "same", label: "One person" }, { value: "two", label: "Two people" }] });
  }

  const isLive = (g: Group) => g.regs.some((r) => r.state === "live" || r.state === "unknown");
  const listOnly: { c: ClientRow; badges: Badge[]; open: string[] }[] = [];
  const seenClient = new Set<string>();
  // Two rows can only fit when the last name, the email or the company is equal.
  const keysOf = (x: Identity) => [`l:${norm(x.last)}`, `e:${x.email.toLowerCase()}`, `c:${normCompany(x.company)}`].filter((k) => k.length > 2);
  const groupsWith = indexBy(groups, (g) => g.regs.flatMap(keysOf));
  const place = new Map(groups.map((g, i) => [g, i]));
  const nearby = (c: ClientRow) => [...new Set(keysOf(c).flatMap(groupsWith))].sort((a, b) => place.get(a)! - place.get(b)!);
  for (const c of client) {
    if (seenClient.has(c.id)) continue;
    seenClient.add(c.id);
    const fit = nearby(c).map((g) => ({ g, how: fits(c, g) })).filter((x) => x.how !== "no");
    let sure = fit.filter((x) => x.how === "sure");
    if (sure.length > 1 && sure.filter((x) => isLive(x.g)).length === 1) sure = sure.filter((x) => isLive(x.g));
    if (sure.length === 0 && fit.length === 1 && !c.company && !c.email && norm(full(c)) === norm(full(fit[0].g.regs[0]))) sure = fit;
    if (sure.length === 1) {
      sure[0].g.client ??= c;
      continue;
    }
    if (sure.length > 1 && sure.every((x) => x.g.open.length)) continue;
    const who = sure.length ? sure : fit;
    const id = `list:${c.id}:${who.map((x) => x.g.regs[0].id).join("|")}`;
    const said = ask({
      id,
      title: who.length ? `Which registration is ${full(c)} from the client's list?` : `${full(c)} is on the client's list and not registered. Print a badge?`,
      why: who.length ? "The client's row does not fit exactly one registration." : "Nobody in the export has this name at this company or email.",
      toClient: who.length
        ? `Your list has ${full(c)}${c.role ? ` (${c.role})` : ""}. Which registration is that: ${who.map((x) => describe(x.g.regs[0])).join(", or ")}?`
        : `${full(c)}${c.role ? ` (${c.role})` : ""} is on your list but has not registered. Is ${full(c)} coming?`,
      evidence: [clientFacts(c), ...who.slice(0, 3).map((x) => regFacts(x.g.regs[0]))],
      options: [
        ...who.slice(0, 3).map((x) => ({ value: `is:${x.g.regs[0].id}`, label: `Row ${x.g.regs[0].row}, ${full(x.g.regs[0])}` })),
        { value: "yes", label: who.length ? "Neither, print a badge" : "Print a badge" },
        { value: "no", label: who.length ? "Neither, no badge" : "No badge" },
      ],
    });
    if (said?.startsWith("is:")) who.find((x) => `is:${x.g.regs[0].id}` === said)!.g.client ??= c;
    else if (said !== "no") {
      listOnly.push({ c, badges: [], open: said ? [] : [id] });
      if (!said) who.forEach((x) => x.g.open.push(id));
    }
  }

  const gone: Badge[] = [], unregistered: Badge[] = [];
  const byName = (b: Badge, x: Identity) => samePerson({ ...parseName(b.name), title: "x", company: b.company, email: b.email }, { ...x, title: "x" }).is === "same";
  const sameNameAs = (b: Badge) => (r: Reg) => [badgeName(r), full(r)].some((n) => norm(n) === norm(b.name));
  // A badge without a number goes to the row it fits best, not to the first namesake.
  const bestFit = (b: Badge): Reg | undefined => {
    const score = (r: Reg) =>
      (sameNameAs(b)(r) ? 16 : 0) + (r.state === "live" ? 8 : 0) + (norm(r.title) === norm(b.title) ? 4 : 0) + (r.conf === b.conf ? 2 : 0) + (groupOf(r).badges.length ? 0 : 1);
    return withLast(norm(parseName(b.name).last)).filter((r) => byName(b, r)).sort((x, y) => score(y) - score(x))[0];
  };
  const withLast = indexBy(registration, (r) => [norm(r.last)]), withNumber = indexBy(registration, (r) => [r.conf]);
  for (const b of printed) {
    const numbered = b.conf ? withNumber(b.conf) : [];
    const reg = numbered.length === 1 ? numbered[0] : (numbered.find(sameNameAs(b)) ?? bestFit(b));
    const walkIn = listOnly.find((x) => b.conf === listNumber(x.c));
    if (walkIn) walkIn.badges.push(b);
    else if (reg) groupOf(reg).badges.push(b);
    else {
      unregistered.push(b);
      const l = listOnly.find((x) => byName(b, x.c));
      if (l) l.badges.push(b);
      else gone.push(b);
    }
  }

  const certain = `complete:${registration.length}`;
  const incomplete = unregistered.length > Math.max(3, printed.length * 0.1) && !answers[certain];
  const people: Person[] = [];
  const reg = { badge: 0, merged: 0, cancelled: 0, waitlisted: 0, ask: 0, unreadable: unreadable.registration };
  const table = { leave: 0, reprint: 0, pull: 0, ask: 0, unreadable: unreadable.printed };

  for (const g of groups) {
    const live = g.regs.filter((r) => r.state === "live");
    const unknown = g.regs.filter((r) => r.state === "unknown");
    const out = g.regs.filter((r) => r.state === "out");
    let coming = live.length > 0;
    if (!g.open.length) {
      const late = live.length ? out.filter((r) => cancelledLater(r, live[0])) : [];
      const why = late.length
        ? `One registration is live, and another was cancelled later (${say(late[0].changed)}). That can mean a duplicate was tidied up, or the trip is off.`
        : !live.length && unknown.length
          ? `The export gives the status "${unknown[0].status || "blank"}", which is not one this page knows.`
          : !live.length && g.client
            ? `The registration is ${norm(g.regs[0].status) || "not live"}, and the client's list still has ${full(g.regs[0])}${g.client.role ? ` as ${g.client.role}` : ""}.`
            : "";
      if (why) {
        const name = full(g.regs[0]);
        const id = `coming:${g.regs.map((r) => `${r.id}/${norm(r.status)}/${r.changed ?? ""}`).sort().join("|")}:${g.client ? "listed" : ""}`;
        const said = ask({
          id, why, title: `Is ${name} still coming?`,
          toClient: late.length
            ? `${name} has a live registration and one that was cancelled on ${say(late[0].changed)}. Is ${name} coming?`
            : `${name}'s registration is marked ${g.regs[0].status || "without a status"}${g.client ? `, and your list has ${name}${g.client.role ? ` as ${g.client.role}` : ""}` : ""}. Is ${name} coming?`,
          evidence: [...g.regs.slice(0, 3).map(regFacts), ...(g.client ? [clientFacts(g.client)] : [])],
          options: [{ value: "yes", label: "Coming" }, { value: "no", label: "Not coming" }],
        });
        if (!said) g.open.push(id);
        coming = said === "yes";
      }
    }
    const p = settle(g, coming, live, rules);
    people.push(p);
    for (const r of g.regs) {
      if (p.action === "ask") reg.ask++;
      else if (p.next) reg[r === (live[0] ?? g.regs[0]) ? "badge" : "merged"]++;
      else reg[r.state === "wait" ? "waitlisted" : "cancelled"]++;
    }
  }
  for (const { c, badges, open } of listOnly) {
    const next: BadgeText = { name: full(c), title: c.title, company: c.company, type: c.role || "Attendee" };
    const p: Person = {
      key: `list:${c.id}`, name: full(c), action: "ask", next: open.length ? null : next, conf: listNumber(c), email: c.email, keep: null, pull: [],
      reasons: [`Only on the client's list, row ${c.row}`], regRows: [], clientRow: c.row, questions: open,
    };
    people.push(open.length ? { ...p, pull: badges } : compare(p, badges, true, rules));
  }
  for (const b of gone) {
    const p: Person = {
      key: `badge:${b.row}`, name: b.name, action: "pull", next: null, conf: b.conf, email: b.email, keep: null, pull: [b],
      reasons: ["No longer in the registration export"], regRows: [], clientRow: null, questions: [],
    };
    if (!incomplete && !answers[certain]) {
      const said = ask({
        id: `gone:${b.conf}:${norm(b.name)}`, title: `Badge ${b.no}, ${b.name}: no registration any more. Pull it?`,
        why: "The badge was printed, and today's export has no row for it, not even a cancelled one.",
        toClient: `We printed a badge for ${b.name} (${b.company}), and the registration is gone from the system. Is ${b.name} coming?`,
        evidence: [badgeFacts(b)], options: [{ value: "pull", label: "Pull the badge" }, { value: "keep", label: "Leave it on the table" }],
      });
      if (!said) Object.assign(p, { action: "ask", questions: [`gone:${b.conf}:${norm(b.name)}`] });
      if (said === "keep") Object.assign(p, { action: "leave", keep: b, pull: [], next: { name: b.name, title: b.title, company: b.company, type: b.type }, reasons: ["No registration, kept because you said so"] });
    }
    people.push(p);
  }

  const counts = { new: 0, reprint: 0, pull: 0, leave: 0, ask: 0 };
  let headcount = 0;
  for (const p of people) {
    if (p.action === "ask") table.ask += p.pull.length;
    else {
      if (p.action === "reprint") table.reprint++;
      if (p.action === "leave") table.leave++;
      table.pull += p.pull.length - (p.action === "reprint" ? 1 : 0);
    }
    if (p.next && p.action !== "ask") headcount++;
    if (p.action === "ask" || p.action === "new" || p.action === "reprint" || p.action === "leave") counts[p.action]++;
  }
  counts.pull = table.pull;
  const accounts = { registration: reg, printed: table };
  if (incomplete)
    return { people: [], questions: [], answered, accounts, counts: { new: 0, reprint: 0, pull: 0, leave: 0, ask: 0 }, headcount: 0,
      incomplete: { missing: unregistered.length, printed: printed.length, examples: unregistered.slice(0, 5).map((b) => b.name) } };

  const names = new Map<string, Person[]>();
  for (const p of people) if (p.next) names.set(norm(p.next.name), [...(names.get(norm(p.next.name)) ?? []), p]);
  for (const same of names.values())
    if (same.length > 1) for (const p of same) p.reasons.push(`Namesake at the desk: ${same.filter((x) => x !== p).map((x) => `${x.next!.name}, ${x.next!.company || "no company"}`).join("; ")}`);
  return { people, questions, answered, accounts, counts, headcount, incomplete: null };
}

const describe = (r: Reg) => [r.title, r.company, r.email].filter(Boolean).join(", ");

function settle(g: Group, coming: boolean, live: Reg[], rules: Rules): Person {
  const best = live[0] ?? g.regs[0];
  const fill = (f: "title" | "company") => best[f] || g.regs.find((r) => r[f])?.[f] || g.client?.[f] || "";
  const p: Person = {
    key: `reg:${best.id}`, name: full(best), action: "none", next: null, conf: best.conf, email: best.email, keep: null, pull: [], reasons: [],
    regRows: g.regs.map((r) => r.row).sort((a, b) => a - b), clientRow: g.client?.row ?? null, questions: g.open,
  };
  if (g.regs.length > 1) p.reasons.push(`Registered ${g.regs.length} times, ${listed(p.regRows)}: ${g.joined}`);
  if (g.open.length) return { ...p, action: "ask", pull: g.badges };
  if (!coming) {
    p.reasons.push(best.state === "wait" ? "Waitlisted, so no badge" : best.state === "out" ? `${best.status} on ${say(best.changed)}` : "Not coming, as you answered");
    return { ...p, action: g.badges.length ? "pull" : "none", pull: g.badges };
  }
  p.next = {
    name: badgeName(best),
    title: (rules.titleFrom === "client" && g.client?.title) || fill("title"),
    company: fill("company"),
    type: g.client?.role || best.type,
  };
  p.reasons.push(...best.repairs);
  return compare(p, g.badges, !!g.client, rules);
}

/** Decides between print, reprint and leave for somebody who is coming. */
function compare(p: Person, badges: Badge[], onClientList: boolean, rules: Rules): Person {
  const next = p.next!;
  const tidy = (s: string) => s.replace(/\s+/g, " ").trim();
  const differs = (b: Badge) => {
    const must: string[] = [], may: string[] = [];
    if (tidy(b.name) !== tidy(next.name)) must.push(`Name: ${b.name} becomes ${next.name}`);
    if (norm(b.type || "Attendee") !== norm(next.type)) must.push(`Badge type: ${b.type || "none"} becomes ${next.type}${onClientList ? ` (client's list, row ${p.clientRow})` : ""}`);
    if (normCompany(b.company) !== normCompany(next.company)) must.push(`Company: ${b.company || "none"} becomes ${next.company || "none"}`);
    if (norm(b.title) !== norm(next.title)) {
      const reprint = rules.titleReprint === "all" || (rules.titleReprint === "client" && onClientList);
      if (reprint) must.push(`Title: ${b.title || "none"} becomes ${next.title || "none"}`);
      else may.push(`Title is now ${next.title || "blank"}, badge says ${b.title || "nothing"}. Left, by your title rule`);
    }
    return { must, may };
  };
  if (!badges.length) return { ...p, action: "new", reasons: p.reasons.length ? p.reasons : ["No badge for this guest in the print file"] };
  const keep = badges.find((b) => !differs(b).must.length);
  if (keep) {
    const pull = badges.filter((b) => b !== keep);
    return { ...p, action: "leave", keep, pull, reasons: [...p.reasons, ...differs(keep).may, ...(pull.length ? [`Second badge ${pull.map((b) => b.no).join(", ")} comes off the table`] : [])] };
  }
  return { ...p, action: "reprint", pull: badges, reasons: [...differs(badges[0]).must, ...p.reasons] };
}

export const PRINT_HEADINGS = ["Badge No.", "Confirmation #", "Name", "Title", "Company", "Badge Type", "Email"];

/** The badges on the table after this run: the print file for the next comparison. */
export function markPrinted(plan: Plan): Table {
  const kept: Badge[] = plan.people.flatMap((p) => (p.action === "ask" ? p.pull : p.action === "leave" && p.keep ? [p.keep] : []));
  let last = Math.max(0, ...plan.people.flatMap((p) => [p.keep, ...p.pull]).map((b) => Number(b?.no.replace(/\D/g, "")) || 0));
  const fresh = plan.people.filter((p) => p.action === "new" || p.action === "reprint");
  return [
    PRINT_HEADINGS,
    ...kept.sort((a, b) => a.row - b.row).map((b) => [b.no, b.conf, b.name, b.title, b.company, b.type, b.email]),
    ...fresh.map((p) => [String(++last).padStart(3, "0"), p.conf, p.next!.name, p.next!.title, p.next!.company, p.next!.type, p.email]),
  ];
}
