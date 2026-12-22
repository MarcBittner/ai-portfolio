export type Parent = "dana" | "sam";

export const TODAY = "2027-01-04";
export const CHILD = "Noor";
export const NAMES: Record<Parent, string> = { dana: "Dana", sam: "Sam" };
export const DAYS = 28;

export const PROTECTED: Record<string, string> = { "2027-01-23": `${CHILD}'s birthday` };
export const EVENTS: Record<string, string> = {
  "2027-01-14": "School science fair, 6 pm",
  "2027-01-20": "Dentist, 3:45 pm",
};

export function addDays(iso: string, n: number): string {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}

export function weekday(iso: string): number {
  return new Date(`${iso}T00:00:00Z`).getUTCDay();
}

export function label(iso: string): string {
  return new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-US", {
    weekday: "short", month: "short", day: "numeric", timeZone: "UTC",
  });
}

/** Mon and Tue with Dana, Wed and Thu with Sam, Friday to Sunday alternate (Dana has Jan 8). */
export function baseOwner(iso: string): Parent {
  const day = weekday(iso);
  if (day === 1 || day === 2) return "dana";
  if (day === 3 || day === 4) return "sam";
  const friday = addDays(iso, day === 0 ? -2 : 5 - day);
  const weeks = Math.round((Date.parse(friday) - Date.parse("2027-01-08")) / 604_800_000);
  return weeks % 2 === 0 ? "dana" : "sam";
}

export type Calendar = Record<string, Parent>;

export function calendar(): Calendar {
  const out: Calendar = {};
  for (let i = 0; i < DAYS; i++) {
    const iso = addDays(TODAY, i);
    out[iso] = baseOwner(iso);
  }
  return out;
}
