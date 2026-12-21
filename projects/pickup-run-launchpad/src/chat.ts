export interface Member {
  name: string;
  messages: number;
  ins: number;
  outs: number;
  phone?: string;
  reliability: number;
}

export interface Slot {
  day: string;
  hour: number;
  mentions: number;
}

export interface CrewImport {
  members: Member[];
  slot: Slot | null;
  court: string | null;
  skipped: number;
  suggestedName: string;
}

const LINE = /^\[?(\d{1,2}\/\d{1,2}\/\d{2,4}),?\s+\d{1,2}:\d{2}(?::\d{2})?\s*(?:AM|PM|am|pm)?\]?\s*(?:-\s*)?([^:]{1,40}):\s*(.*)$/;
const SYSTEM = /(added|joined|left|removed|changed the subject|created group|end-to-end)/i;
const IN = /\b(i'?m in|im in|in\b|count me in|i'?ll be there|coming|down)\b/i;
const OUT = /\b(i'?m out|im out|out\b|can'?t make|cant make|not tonight|pass)\b/i;
const DAYS: Record<string, string> = {
  sat: "Saturday", saturday: "Saturday", sun: "Sunday", sunday: "Sunday", mon: "Monday", monday: "Monday",
  tue: "Tuesday", tues: "Tuesday", tuesday: "Tuesday", wed: "Wednesday", wednesday: "Wednesday",
  thu: "Thursday", thurs: "Thursday", thursday: "Thursday", fri: "Friday", friday: "Friday",
};
const WHEN = /\b(sat(?:urday)?|sun(?:day)?|mon(?:day)?|tues?(?:day)?|wed(?:nesday)?|thu(?:rs(?:day)?)?|fri(?:day)?)\b[^0-9\n]{0,12}(\d{1,2})(?::\d{2})?\s*(am|pm)?/i;
const COURT = /\b(?:at|@)\s+((?:[A-Z][\w'.-]*)(?:\s+(?:[A-Z][\w'.-]*|Park|Courts?|Gym|Rec|Center|Centre)){0,3})/;
const PHONE = /\+?\d[\d\s().-]{8,}\d/;

export function parseChat(text: string): CrewImport {
  const byName = new Map<string, Member>();
  const slots = new Map<string, Slot>();
  const courts = new Map<string, number>();
  let skipped = 0;
  for (const raw of text.split(/\r?\n/)) {
    const m = LINE.exec(raw.trim());
    const added = !m && /^\[?\d{1,2}\/\d{1,2}\/\d{2,4}.*?(?:-|\])\s*.+?\sadded\s+(.+)$/i.exec(raw.trim());
    if (added) {
      ensure(byName, added[1]!.trim());
      skipped++;
      continue;
    }
    if (!m) {
      if (raw.trim()) skipped++;
      continue;
    }
    const name = m[2]!.trim();
    const body = m[3]!;
    if (SYSTEM.test(body) && !/\b(in|out)\b/i.test(body.slice(0, 6))) {
      skipped++;
      continue;
    }
    const mem = ensure(byName, name);
    mem.messages++;
    if (OUT.test(body)) mem.outs++;
    else if (IN.test(body)) mem.ins++;
    const ph = PHONE.exec(body);
    if (ph) mem.phone = ph[0].replace(/[^\d+]/g, "");
    const w = WHEN.exec(body);
    if (w) {
      let hour = Number(w[2]);
      const ap = (w[3] ?? "").toLowerCase();
      if (ap === "pm" && hour < 12) hour += 12;
      if (!ap && hour >= 1 && hour <= 7) hour += 12;
      if (hour >= 0 && hour <= 23) {
        const day = DAYS[w[1]!.toLowerCase()] ?? w[1]!;
        const key = `${day}@${hour}`;
        const s = slots.get(key) ?? { day, hour, mentions: 0 };
        s.mentions++;
        slots.set(key, s);
      }
    }
    const c = COURT.exec(body);
    if (c) courts.set(c[1]!, (courts.get(c[1]!) ?? 0) + 1);
  }
  const members = [...byName.values()].map((x) => ({ ...x, reliability: reliability(x) }));
  members.sort((a, b) => b.reliability - a.reliability || b.messages - a.messages || a.name.localeCompare(b.name));
  const slot = [...slots.values()].sort((a, b) => b.mentions - a.mentions || a.hour - b.hour)[0] ?? null;
  const court = [...courts.entries()].sort((a, b) => b[1] - a[1])[0]?.[0] ?? null;
  const suggestedName = court ? `${court} ${slot ? slot.day + " " : ""}Run` : slot ? `${slot.day} Run` : "Our Run";
  return { members, slot, court, skipped, suggestedName };
}

function ensure(map: Map<string, Member>, name: string): Member {
  let m = map.get(name);
  if (!m) {
    m = { name, messages: 0, ins: 0, outs: 0, reliability: 0 };
    map.set(name, m);
  }
  return m;
}

export function reliability(m: { ins: number; outs: number }): number {
  const answered = m.ins + m.outs;
  if (answered === 0) return 0;
  return Math.round((m.ins / answered) * 100) / 100;
}

export function formatHour(h: number): string {
  const ap = h >= 12 ? "pm" : "am";
  const x = h % 12 === 0 ? 12 : h % 12;
  return `${x}${ap}`;
}
