import type { Answer, Clinic, Settings } from "./types";

export function day(iso: string | null): string {
  if (!iso) return "No date yet";
  return new Date(`${iso}T12:00:00Z`).toLocaleDateString("en-US", { weekday: "long", month: "long", day: "numeric", timeZone: "UTC" });
}

export const plural = (n: number, one: string) => `${n} ${one}${n === 1 ? "" : "s"}`;
export const share = (part: number, whole: number) => `${whole ? Math.round((1000 * part) / whole) / 10 : 0}%`;

export function headline(clinics: Clinic[], goLive: string): string {
  const go = clinics.filter((c) => c.decision === "Go").length, n = clinics.length;
  const who = go < n ? `${go} of ${n} clinics` : n === 1 ? "The only clinic" : `All ${n} clinics`;
  return `${who} can go live on ${day(goLive)}`;
}

export function stands(c: Clinic): string {
  if (c.decision === "Go") return "Inside every limit";
  if (!c.needed) return "The open questions alone are not enough";
  return [
    c.needed.length ? `${plural(c.needed.length, "answer")}, due ${day(c.answer_by)}` : "",
    c.more_days ? `${c.more_days} more working day${c.more_days === 1 ? "" : "s"} of calls` : "",
  ].filter(Boolean).join(", and ");
}

/** The first clinic on hold that an answer can move. */
export const nextUp = (clinics: Clinic[]) => clinics.find((c) => c.decision === "Hold" && c.needed && c.needed.length > 0);

/** A second phrase for the same clinic is added to the first, it does not replace it. */
export function added(before: Answer | undefined, a: Answer): Answer {
  return a.sign_off !== undefined && before?.value ? { ...a, value: `${before.value}, ${a.value}` } : a;
}

export type Saved = { answers: Record<string, Answer>; settings: Settings };

export function load(raw: string | null): Saved | null {
  try {
    const d = JSON.parse(raw ?? "");
    const ok = d.answers && !Array.isArray(d.answers) && Object.values(d.answers).every((a: any) => a.who === "staff" || a.who === "sheet")
      && typeof d.settings.today === "string" && typeof d.settings.go_live === "string" && Array.isArray(d.settings.holidays)
      && ["min_calls", "wrong_pct", "staff_pct"].every((k) => typeof d.settings.limits[k] === "number");
    return ok ? { answers: d.answers, settings: d.settings } : null;
  } catch {
    return null;
  }
}
