import type { Row } from "./csv";
import { DAY, now, parseWhen, showDay, showShort, span } from "./dates";
import { Directory, leavingNote, NOBODY, readPeople, staying, type Person } from "./people";
import { buildRecord } from "./record";
import { account, ACCOUNTS, SYSTEM, SYSTEMS, table, yes, type Account, type AccountSystem, type ExportFile, type SystemId } from "./systems";

export { NOBODY };
export const NONE = "@none";

export type State = "open" | "lingering" | "unproven" | "ask" | "sent" | "accepted" | "closed" | "due";
export type Act = "promote" | "handover" | "disable" | "forward" | "revoke" | "rotate" | "reassign" | "wipe" | "retire" | "recover" | "refresh";

export interface Path {
  id: string; system: SystemId; key: string; kind: "account" | "forward" | "grant" | "shared" | "device" | "job";
  label: string; how: string; state: State; why: string; outlives: string; reaches: boolean;
  evidence?: { file: string; takenAt: number; line?: number };
  candidates?: Person[]; usedAt?: number; row?: Row; admin?: boolean;
}
export interface Step {
  id: string; act: Act; system: SystemId; when: "before" | "at" | "now"; title: string; why: string; paths: string[];
  status: "ready" | "needs-person" | "waits" | "sent" | "later" | "manual"; choose?: string; pick?: string; refusal?: string;
}
export interface Action { at: number; person: string; step: string; paths: string[]; title: string; pick?: string; }
export interface Known { person: string; id: string; system: SystemId; key: string; label: string; how: string; reaches: boolean; }
export interface Signed { by: string; at: number; record: string; }
export interface Tenant { files: Partial<Record<SystemId, string>>; visits: Record<string, number>; }
export type Reach = AccountSystem | "devices";

export interface Desk {
  mode: "sample" | "own"; asOf: number; idp: "entra" | "google"; reach: Record<Reach, boolean>;
  files: Partial<Record<SystemId, ExportFile>>;
  answers: Record<string, string>; picks: Record<string, string>; actions: Action[];
  exceptions: Record<string, { reason: string; until: number }>;
  known: Known[]; seen: Partial<Record<SystemId, string[]>>; told: Record<string, boolean>; signed: Record<string, Signed>;
  tenant?: Tenant;
}
export interface LeaverView {
  person: Person; phase: "left" | "leaving"; paths: Path[]; verdict: "open" | "unfinished" | "leaving" | "closed";
  steps: Step[]; usedAfter: Path[]; blockers: string[]; signed?: Signed; reopened: boolean;
}
export interface Report {
  people: Person[]; problems: string[]; leavers: LeaverView[]; partial: Partial<Record<SystemId, { missing: number; of: number }>>;
  headline: { closedTickets: number; notClosed: number; records: number };
}

export const emptyDesk = (mode: Desk["mode"]): Desk => ({
  mode, asOf: now(), idp: "entra", reach: { entra: true, google: true, slack: false, care: true, devices: true },
  files: {}, answers: {}, picks: {}, actions: [], exceptions: {}, known: [], seen: {}, told: {}, signed: {},
});

const ROLE: Record<string, string> = { slack: "Slack administrator", care: "Care platform administrator" };
const PENDING = /pending/i;

interface Owned { system: SystemId; key: string; id: string; row: Row; line: number; person?: Person; ask?: Person[]; how: string; acc?: Account; }

const nobody: Person = { id: NOBODY, name: "No one on the staff list", title: "Live accounts without an owner", emails: [], names: [],
  left: true, lastDay: null, involuntary: false, ticket: "", ticketClosed: false };

class Reading {
  readonly dir: Directory; readonly problems: string[]; readonly owned: Owned[] = [];
  readonly partial: Report["partial"] = {};
  private keys = new Map<SystemId, Map<string, Owned>>();
  constructor(readonly d: Desk) {
    const hr = d.files.hr;
    const read = hr ? readPeople(table("hr", hr), hr.takenAt) : { people: [], problems: [] };
    this.dir = new Directory(read.people); this.problems = read.problems;
    for (const s of SYSTEMS) if (s.id !== "hr" && d.files[s.id]) this.readSystem(s.id, d.files[s.id]!);
    for (const s of SYSTEMS) {
      const before = d.seen[s.id], have = this.keys.get(s.id);
      if (!before || !have) continue;
      const others = before.filter((k) => !d.known.some((n) => n.system === s.id && n.key === k));
      const missing = others.filter((k) => !have.has(k)).length;
      if (missing >= 2 && missing > others.length * 0.1) this.partial[s.id] = { missing, of: others.length };
    }
  }
  private readSystem(system: SystemId, file: ExportFile) {
    const t = table(system, file), keys = new Map<string, Owned>();
    this.keys.set(system, keys);
    t.rows.forEach((row, i) => {
      const key = SYSTEM[system].key(row), id = `${system}:${key}`;
      const base = { system, key, id, row, line: t.lines[i], how: "by address" };
      if (system === "shared") {
        const holders = row["known by"].split(/[;,]/).map((e) => e.trim()).filter(Boolean);
        const people = new Set(holders.map((e) => this.dir.owner([e], "", "").person).filter((p) => p && !staying(p)));
        keys.set(key, base);
        for (const person of people) this.owned.push({ ...base, person });
        return;
      }
      const acc = ACCOUNTS.includes(system as AccountSystem) ? account(system as AccountSystem, row) : undefined;
      const emails = acc ? acc.emails : [row["user"] ?? row["primary user upn"] ?? row["runs as"] ?? ""];
      const said = this.d.answers[id];
      const entry: Owned = { ...base, acc };
      if (said === NOBODY) Object.assign(entry, { person: nobody, how: "your decision" });
      else if (said && this.dir.byId.has(said)) Object.assign(entry, { person: this.dir.byId.get(said), how: "your answer" });
      else {
        const o = acc ? this.dir.owner(emails, acc.name, key) : this.dir.owner(emails, "", "");
        const leaver = o.candidates.some((c) => !staying(c));
        if (o.person) entry.person = o.person;
        else if (leaver && said !== NONE) Object.assign(entry, { ask: o.candidates, how: "name only" });
        else if ((!o.candidates.length || said === NONE) && (acc ? acc.active : system === "devices" && emails[0]))
          Object.assign(entry, { person: nobody, ask: [], how: "no match" });
      }
      keys.set(key, entry); this.owned.push(entry);
    });
  }
  row = (system: SystemId, key: string) => this.keys.get(system)?.get(key);
  has = (system: SystemId) => this.keys.has(system);
  staffKeys(system: SystemId): string[] {
    const all = [...(this.keys.get(system) ?? new Map<string, Owned>()).values()];
    return all.filter((o) => system === "shared" || system === "jobs" || (o.person && o.person !== nobody && staying(o.person))).map((o) => o.key);
  }
  lastSent = (pathId: string) => this.d.actions.filter((a) => a.paths.includes(pathId)).at(-1);
}

type Verdict = { state: State; why: string };

/** The rules that hold for every kind of access: a removal we sent, an export too old to prove anything, a row that is gone. */
function judge(r: Reading, person: Person, phase: LeaverView["phase"], id: string, system: SystemId, live: boolean | "gone", closedWhy: string, open: () => Verdict): Verdict {
  const file = r.d.files[system], sent = r.lastSent(id), name = SYSTEM[system].name;
  if (!file) return { state: "unproven", why: `There is no ${name} export any more.` };
  if (sent && file.takenAt <= sent.at) return { state: "sent", why: `Sent ${showShort(sent.at)}. Only an export taken after that can prove it.` };
  if (phase === "leaving") return live === true ? { state: "due", why: `In use until ${showShort(person.lastDay!)}.` } : { state: "closed", why: closedWhy };
  if (person.lastDay !== null && file.takenAt <= person.lastDay)
    return { state: "unproven", why: `This export was taken ${showShort(file.takenAt)}, before the last day ended. It cannot show what is true now.` };
  if (live === "gone") {
    const p = r.partial[system];
    return p ? { state: "unproven", why: `The row is gone, but so are ${p.missing} of ${p.of} accounts of current staff. This export looks cut short.` }
      : { state: "closed", why: "The row is no longer in the export, and the rest of the export is complete." };
  }
  if (!live) return { state: "closed", why: closedWhy };
  const v = open();
  return sent ? { state: v.state, why: `The removal was sent ${showShort(sent.at)}, but the newer export still shows it. ${v.why}` } : v;
}

function pathsOf(r: Reading, person: Person, phase: LeaverView["phase"]): Path[] {
  const d = r.d, mine = r.owned.filter((o) => (o.person ? o.person.id === person.id : o.ask?.some((c) => c.id === person.id)));
  const known = d.known.filter((k) => k.person === person.id && !mine.some((o) => o.id === k.id));
  const since = person.lastDay;
  const out: Path[] = [];
  const proof = (system: SystemId, line?: number) => { const f = d.files[system]; return f && { file: f.name, takenAt: f.takenAt, line }; };
  const accountOff = (system: AccountSystem, email?: string) => {
    const all = out.filter((p) => p.system === system && (!email || p.key === email));
    return all.length > 0 && all.every((p) => p.state === "closed");
  };
  const add = (o: { system: SystemId; key: string; id: string; how: string; row?: Row; line?: number }, more: Omit<Path, "id" | "system" | "key" | "how" | "evidence" | "row">) =>
    out.push({ id: o.id, system: o.system, key: o.key, how: o.how, row: o.row, evidence: proof(o.system, o.line), ...more });

  const idpFirst = [d.idp, ...ACCOUNTS.filter((a) => a !== d.idp)];
  for (const system of idpFirst) for (const o of mine.filter((m) => m.system === system)) {
    const a = o.acc!, own = system === "entra" || system === "google" || !a.sso, isIdp = system === d.idp;
    const usedAt = phase === "left" && since !== null && a.lastUse !== null && a.lastUse > since ? a.lastUse : undefined;
    const outlives = isIdp ? "This is the main sign-in" : own ? "Yes: it has its own password" : "Partly: open sessions and the account stay";
    const base = { kind: "account" as const, label: o.key, outlives, reaches: d.reach[system], usedAt, admin: a.admin && a.active };
    if (o.ask) {
      const why = person === nobody ? `Live, and nobody on the staff list fits "${a.name}".`
        : `Only the name "${a.name}" fits. ${a.active ? "The account is live." : "The account is off."}${a.lastUse ? ` Last sign-in ${showShort(a.lastUse)}.` : ""}`;
      add(o, a.active ? { ...base, usedAt: undefined, state: "ask", why, candidates: o.ask } : { ...base, usedAt: undefined, ...judge(r, person, phase, o.id, system, false, `${why} Status "${a.status}".`, () => ({ state: "open", why: "" })) });
      continue;
    }
    const v = judge(r, person, phase, o.id, system, a.active, `Status "${a.status}" in an export taken after the last day.`, () => {
      if (PENDING.test(a.status)) return { state: "open", why: `The platform is holding the removal. Status: "${a.status}".` };
      if (!a.known) return { state: "open", why: `Status "${a.status}" is not one this desk knows, so it counts as open.` };
      if (!own && accountOff(d.idp)) return { state: "lingering", why: "No new sign-in is possible, but the account is live and an open session keeps working." };
      return { state: "open", why: own && !isIdp ? "Live, with a password of its own." : "Live." };
    });
    add(o, { ...base, ...v });
  }
  for (const o of mine.filter((m) => m.system === "forwards" || m.system === "grants")) {
    const fwd = o.system === "forwards", user = o.row["user"].toLowerCase(), off = accountOff("google", user);
    const live = (fwd ? yes(o.row["forwardenabled"]) : true) && !off;
    const v = judge(r, person, phase, o.id, o.system, live, off ? "The Google account is suspended, so this no longer runs." : "Switched off.",
      () => ({ state: "open", why: fwd ? `Every new mail still goes to ${o.row["forwardto"]}.` : "This app can still read data without a password." }));
    // The mailbox account decides here, so a suspended account settles it whatever the age of this export.
    add(o, { kind: fwd ? "forward" : "grant", label: fwd ? `Forward to ${o.row["forwardto"]}` : o.row["displaytext"] || o.row["clientid"], reaches: d.reach.google,
      outlives: "Yes: until the Google account is suspended", ...(off ? { state: "closed" as const, why: "The Google account is suspended, so this no longer runs." } : v) });
  }
  const shared = (o: { system: SystemId; key: string; id: string; how: string; row?: Row; line?: number }, row: Row) => {
    const changed = parseWhen(row["last changed"]), safe = phase === "left" && since !== null && changed !== null && changed > since;
    const v = safe ? { state: "closed" as const, why: `Password changed ${showShort(changed)}, after the last day.` }
      : judge(r, person, phase, o.id, "shared", true, "", () => ({ state: "open", why: changed === null ? "There is no readable date for the last password change." : `Same password since ${showShort(changed)}.` }));
    add({ ...o, row }, { kind: "shared", label: `${row["login"]} (${row["system"]})`, outlives: "Yes: the password is in someone's head", reaches: yes(row["reaches member records"]), ...v });
  };
  for (const o of mine.filter((m) => m.system === "shared")) shared(o, o.row);
  for (const o of mine.filter((m) => m.system === "devices")) {
    const s = o.row["device state"], pending = PENDING.test(s), seen = parseWhen(o.row["last check-in"]), enc = yes(o.row["encrypted"]);
    const label = `${o.row["device name"]} (${o.row["ownership"] || "ownership not stated"}${enc ? "" : ", not encrypted"})`;
    const base = { kind: "device" as const, label, outlives: "Yes: synced files are on the device", reaches: d.reach.devices };
    if (o.ask) { add(o, { ...base, state: "ask", why: "Managed, and its user is not on the staff list.", candidates: [] }); continue; }
    add(o, { ...base, ...judge(r, person, phase, o.id, "devices", !/^(wiped|retired|deleted|unenrolled)$/i.test(s), `Device state "${s}".`, () => ({
      state: "lingering",
      why: pending ? `The removal waits until the device goes online. ${seen === null ? "No check-in on record." : `Last seen ${showShort(seen)}.`}` : "Still managed under this person, with their files on it." })) });
  }
  for (const o of mine.filter((m) => m.system === "jobs"))
    add(o, { kind: "job", label: `${o.row["job"]} (${o.row["system"]})`, outlives: "No: it stops with the account", reaches: yes(o.row["reaches member records"]),
      ...judge(r, person, phase, o.id, "jobs", true, "", () => ({ state: "lingering", why: `Runs as this person. If it stops: ${o.row["if it stops"]}.` })) });

  for (const k of known) {
    const now = r.row(k.system, k.key);
    const base = { kind: ({ forwards: "forward", grants: "grant", shared: "shared", devices: "device", jobs: "job" } as Record<string, Path["kind"]>)[k.system] ?? "account",
      label: k.label, outlives: "", reaches: k.reaches };
    if (now && k.system === "shared") shared({ ...k, line: now.line }, now.row);
    else if (now && (k.system === "devices" || k.system === "jobs"))
      add({ ...k, row: now.row, line: now.line }, { ...base, ...judge(r, person, phase, k.id, k.system, false, `Now under ${now.person?.name ?? "someone else"}.`, () => ({ state: "open", why: "" })) });
    else if (!now) add(k, { ...base, ...judge(r, person, phase, k.id, k.system, "gone", "The row is no longer in the export.", () => ({ state: "open", why: "" })) });
  }
  for (const p of out) {
    const ex = d.exceptions[`${person.id}/${p.id}`];
    if (ex && ex.until > d.asOf && !refuseException(p))
      Object.assign(p, { state: "accepted", why: `Accepted until ${showDay(ex.until)}: ${ex.reason}` });
  }
  return out;
}

function refuseException(p: Path): string | undefined {
  if (p.state === "open") return "This way in is still open. It has to be closed, not accepted.";
  if (p.state === "ask") return "Answer first whose account this is.";
  if (p.state !== "lingering") return "A fresh export settles this. There is nothing to accept.";
  if (p.kind === "device" && !PENDING.test(p.row?.["device state"] ?? "")) return "Send the wipe or the removal first. Then the wait for it can be accepted.";
  if (p.kind === "device") return yes(p.row?.["encrypted"]) ? undefined
    : "This device is not encrypted, so anyone who holds it can read the files. Get it back, or hand it to the security lead as lost.";
  return p.reaches ? "This reaches member records, so it cannot be left as it is." : undefined;
}

const VERB: Partial<Record<Act, string>> = { disable: "Close", forward: "Switch off", revoke: "Revoke app grants:", rotate: "Change the password of", wipe: "Wipe", retire: "Remove company data from" };

function stepsOf(r: Reading, person: Person, phase: LeaverView["phase"], paths: Path[]): Step[] {
  const d = r.d, steps: Step[] = [], leaving = phase === "leaving", planned = leaving && !person.involuntary;
  const live = (p: Path) => ["open", "lingering", "due"].includes(p.state);
  const cut = leaving ? "at" as const : "now" as const;
  const push = (s: Omit<Step, "id" | "status"> & { status?: Step["status"] }) => {
    const step: Step = { status: s.when === "at" ? "later" : "ready", ...s, id: `${s.act}:${s.system}` };
    if (s.choose) {
      step.pick = d.picks[`${person.id}/${step.id}`];
      const mine = d.actions.filter((a) => a.person === person.id && a.step === step.id).at(-1);
      if (mine && d.files[s.system]!.takenAt <= mine.at) step.status = "sent";
      else {
        step.refusal = step.pick ? refusePick(r, s.act, s.system, step.pick) : undefined;
        if (!step.pick || step.refusal) step.status = "needs-person";
      }
    }
    steps.push(step);
    return step;
  };
  const group = (act: Act, system: SystemId, found: Path[], why: string, extra: Partial<Step> = {}) => {
    const todo = found.filter(live), sent = found.filter((p) => p.state === "sent");
    const use = todo.length ? todo : sent;
    if (!use.length) return;
    push({ act, system, when: cut, title: `${VERB[act]} ${use.map((p) => (act === "forward" ? p.label.toLowerCase().replace("forward ", "mail forwarding ") : p.label)).join(", ")}${act === "disable" ? ` in ${SYSTEM[system].name}` : ""}`, why,
      paths: use.map((p) => p.id), ...(todo.length ? extra : { status: "sent" as const }) });
  };
  const of = (s: SystemId) => paths.filter((p) => p.system === s);
  const jobs = of("jobs").filter((p) => live(p) || p.state === "sent");
  const handover = () => jobs.length && push({ act: "handover", system: "jobs", when: planned ? "before" : cut, title: `Move ${jobs.map((p) => p.label).join(", ")} to someone who stays`,
    paths: jobs.map((p) => p.id), choose: "Runs as from now on",
    why: planned ? "It stops the moment the account closes, and there is still time to move it." : "It stops with the account. That does not delay the cut: moving it comes right after." });

  const waits = new Set<SystemId>();
  for (const system of ["care", "slack"] as const) {
    if (!of(system).some((p) => p.admin && !PENDING.test(p.row?.["status"] ?? "") && (live(p) || p.state === "sent"))) continue;
    const others = r.owned.filter((o) => o.system === system && o.acc!.admin && o.acc!.active && o.person && o.person !== nobody && o.person.id !== person.id);
    if (others.some((o) => staying(o.person!))) continue;
    const also = others.map((o) => o.person!).filter((p) => p.lastDay! > d.asOf);
    const s = push({ act: "promote", system, when: leaving ? "before" : "now", title: `Name a new ${ROLE[system]}`, paths: [], choose: "New administrator",
      why: also.length ? `There is no other administrator who stays: ${also.map(leavingNote).join(", ")}. After that nobody could manage accounts.` : "This is the last administrator. Closing the account now would lock everyone out of account management." });
    if (s.status === "needs-person") waits.add(system);
  }
  if (planned) handover();
  const disable = (system: AccountSystem) => {
    const all = of(system), held = all.filter((p) => PENDING.test(p.row?.["status"] ?? "") && live(p) || (p.state === "sent" && r.lastSent(p.id)?.step === "reassign:care"));
    group("disable", system, all.filter((p) => !held.includes(p)), system === d.idp ? "First, because most apps sign in through it. Open sessions are ended too."
      : system === "google" ? "It has its own password here, so closing the main sign-in does not reach it. Suspend, do not delete: the mail and files stay available."
      : all.some((p) => p.outlives.startsWith("Yes")) ? "It has its own password. Closing the main sign-in changes nothing here." : "Ends open sessions and stops the account from coming back.",
    waits.has(system) ? { status: "waits" } : {});
    if (held.length) push({ act: "reassign", system, when: cut, title: "Give the open visits to someone else", paths: held.map((p) => p.id), choose: "Takes over the visits",
      why: `The platform accepted the removal but holds it: "${held[0].row!["status"]}". Until the visits move, the login works.` });
  };
  const google = () => {
    group("revoke", "grants", of("grants"), "A grant keeps working after a password change, as long as the account is active.");
    group("forward", "forwards", of("forwards"), "Before the suspension: mail settings cannot be changed on a suspended account.");
    disable("google");
  };
  const middle = () => { disable("care"); disable("slack"); };
  if (d.idp === "google") { google(); disable("entra"); } else { disable("entra"); google(); }
  middle();
  group("rotate", "shared", of("shared"), leaving ? "Not earlier: they still need it to work, and would learn the new one." : "Taking a name off the list is not enough. The old password still works.");
  const devices = of("devices"), pending = devices.filter((p) => PENDING.test(p.row?.["device state"] ?? "") && p.state === "lingering");
  const company = (p: Path) => /^(corporate|company)$/i.test(p.row?.["ownership"] ?? "");
  group("wipe", "devices", devices.filter((p) => company(p) && !pending.includes(p)), "Company device: everything on it goes.");
  group("retire", "devices", devices.filter((p) => !company(p) && !pending.includes(p)), "Personal, or ownership not stated: only company data goes. A full wipe would erase private photos.");
  if (pending.length) {
    const seen = parseWhen(pending[0].row!["last check-in"]), enc = pending.every((p) => yes(p.row!["encrypted"]));
    push({ act: "recover", system: "devices", when: "now", status: "manual", paths: pending.map((p) => p.id), title: `Get ${pending.map((p) => p.row!["device name"]).join(", ")} back`,
      why: `The wipe runs only when the device goes online${seen === null ? "" : `; it has been silent for ${span(d.asOf - seen)}`}. ` + (enc ? "It is encrypted, so you may accept this with a date to check again."
        : "It is not encrypted, so this cannot be accepted. Send a courier today, and tell the security lead if it does not come back.") });
  }
  if (!planned) handover();
  const doubtful = [...new Set(paths.filter((p) => p.state === "unproven").map((p) => p.system))];
  for (const system of doubtful) push({ act: "refresh", system, when: "now", status: "manual", title: `Take a fresh ${SYSTEM[system].name} export`, paths: of(system).filter((p) => p.state === "unproven").map((p) => p.id),
    why: r.partial[system] ? "The last one looks cut short. Remove any filter before exporting." : "The one loaded here is older than the last day, so it proves nothing either way." });
  return steps;
}

function refusePick(r: Reading, act: Act, system: SystemId, id: string): string | undefined {
  const p = r.dir.byId.get(id);
  if (!p) return "This person is no longer on the staff list.";
  if (!staying(p)) return p.lastDay! > r.d.asOf ? `${leavingNote(p)}, so this would have to be done again.` : `${p.name} has already left.`;
  const where = act === "handover" ? r.d.idp : (system as AccountSystem);
  const acc = r.owned.find((o) => o.system === where && o.person?.id === id && o.acc!.active);
  if (!acc) return `${p.name} has no active account in ${SYSTEM[where].name}.`;
  if (act === "promote" && !acc.acc!.mfa) return `${p.name} signs in to ${SYSTEM[where].name} without a second factor. An administrator needs one.`;
}

function look(r: Reading, person: Person): LeaverView {
  const d = r.d, phase = person.lastDay !== null && person.lastDay > d.asOf ? "leaving" : "left";
  const paths = pathsOf(r, person, phase), usedAfter = paths.filter((p) => p.usedAt !== undefined);
  const blockers: string[] = [], idp = d.files[d.idp];
  if (phase === "left" && person !== nobody && !(idp && person.lastDay !== null && idp.takenAt > person.lastDay))
    blockers.push(`There is no ${SYSTEM[d.idp].name} export from after the last day.`);
  const undone = paths.filter((p) => p.state !== "closed" && p.state !== "accepted");
  const verdict = phase === "leaving" ? "leaving" : undone.some((p) => p.state === "open") ? "open" : undone.length || blockers.length ? "unfinished" : "closed";
  const signed = d.signed[person.id];
  return { person, phase, paths, verdict, steps: stepsOf(r, person, phase, paths), usedAfter, blockers, signed, reopened: !!signed && verdict !== "closed" };
}

const RANK = { open: 0, unfinished: 1, leaving: 2, closed: 3 };

export function analyse(d: Desk): Report {
  const r = new Reading(d);
  const leavers = r.dir.people.filter((p) => !staying(p)).map((p) => look(r, p))
    .sort((a, b) => RANK[a.verdict] - RANK[b.verdict] || a.person.lastDay! - b.person.lastDay!);
  const left = leavers.filter((l) => l.phase === "left"), tickets = left.filter((l) => l.person.ticketClosed);
  const headline = { closedTickets: tickets.length, notClosed: tickets.filter((l) => l.verdict !== "closed").length,
    records: left.filter((l) => l.paths.some((p) => p.state === "open" && p.reaches)).length };
  const stray = look(r, nobody);
  if (r.dir.people.length && stray.paths.some((p) => p.state !== "closed")) leavers.push(stray);
  return { people: r.dir.people, problems: r.problems, leavers, partial: r.partial, headline };
}

/** Remembers every way in it has seen, so that a row that disappears later still has to be accounted for. */
export function loadFile(d: Desk, system: SystemId, file: ExportFile): Desk {
  table(system, file);
  const remember = (from: Desk, known: Known[]) => {
    const all = [...known];
    for (const l of analyse(from).leavers) for (const p of l.paths) if (p.state !== "ask" && !all.some((k) => k.person === l.person.id && k.id === p.id))
      all.push({ person: l.person.id, id: p.id, system: p.system, key: p.key, label: p.label, how: p.how, reaches: p.reaches });
    return all;
  };
  const next = { ...d, files: { ...d.files, [system]: file }, known: remember(d, d.known) };
  next.known = remember(next, next.known);
  const r = new Reading(next), seen = { ...d.seen };
  for (const s of SYSTEMS) if (r.has(s.id) && !r.partial[s.id]) seen[s.id] = r.staffKeys(s.id);
  return { ...next, seen };
}

export const acceptShort = (d: Desk, system: SystemId): Desk => ({ ...d, seen: { ...d.seen, [system]: new Reading(d).staffKeys(system) } });
export const answer = (d: Desk, pathId: string, owner: string): Desk =>
  ({ ...d, answers: { ...d.answers, [pathId]: owner }, known: d.known.filter((k) => k.id !== pathId) });
export const pick = (d: Desk, step: string, person: string): Desk => ({ ...d, picks: { ...d.picks, [step]: person } });
export const tell = (d: Desk, person: string, done: boolean): Desk => ({ ...d, told: { ...d.told, [person]: done } });

export const viewOf = (d: Desk, person: string) => analyse(d).leavers.find((l) => l.person.id === person);
export const readySteps = (l: LeaverView | undefined) => (l?.steps ?? []).filter((s) => s.status === "ready");

/** The sample has its own clock; real files are judged against the moment of the click. */
const clock = (d: Desk): Desk => (d.mode === "own" ? { ...d, asOf: now() } : d);

export function markSent(before: Desk, person: string): Desk {
  const d = clock(before);
  const done = readySteps(viewOf(d, person)).map((s): Action => ({ at: d.asOf, person, step: s.id, paths: s.paths, title: s.title, pick: s.pick }));
  return { ...d, actions: [...d.actions, ...done] };
}

type Result = { desk: Desk; error?: string };

export function except(before: Desk, person: string, pathId: string, reason: string, until: number | null): Result {
  const d = clock(before);
  const p = viewOf(d, person)?.paths.find((x) => x.id === pathId);
  const error = !p ? "This entry is no longer there." : refuseException(p)
    ?? (reason.trim().length < 3 ? "Write the reason. It goes into the closing record." : undefined)
    ?? (until === null || until <= d.asOf ? "Choose a later date to check again." : undefined)
    ?? (until! > d.asOf + 30 * DAY ? "At most 30 days. After that someone has to look again." : undefined);
  return error ? { desk: d, error } : { desk: { ...d, exceptions: { ...d.exceptions, [`${person}/${pathId}`]: { reason: reason.trim(), until: until! } } } };
}

export function sign(before: Desk, person: string, by: string): Result {
  const d = clock(before);
  const l = viewOf(d, person);
  const error = !l || l.verdict !== "closed" ? "Not every way in is proven closed yet."
    : l.usedAfter.length && !d.told[person] ? "The account was used after the last day. Pass that to the security lead first."
    : !by.trim() ? "Write your name." : undefined;
  if (error) return { desk: d, error };
  const signed = { by: by.trim(), at: d.asOf };
  return { desk: { ...d, signed: { ...d.signed, [person]: { ...signed, record: buildRecord(d, l!, signed) } } } };
}
