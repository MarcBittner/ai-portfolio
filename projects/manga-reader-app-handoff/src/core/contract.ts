export type Locale = "en" | "es";
export type Panel = { scene: string; alt: string; en: string; es: string };
export type Page = { id: string; panels: Panel[] };
export type Chapter = { series: string; chapter: number; title: string; pages: Page[] };

export type ContractResult = { ok: true; chapter: Chapter } | { ok: false; problems: string[] };

const text = (v: unknown): v is string => typeof v === "string" && v.length > 0;
const record = (v: unknown): v is Record<string, unknown> => typeof v === "object" && v !== null && !Array.isArray(v);

/** Checks the partner team's chapter payload before anything is drawn from it. */
export function checkChapter(payload: unknown): ContractResult {
  if (!record(payload)) return { ok: false, problems: ["response is not an object"] };
  const problems: string[] = [];
  if (!text(payload.series)) problems.push("series: expected text");
  if (!text(payload.title)) problems.push("title: expected text");
  if (typeof payload.chapter !== "number") problems.push("chapter: expected a number");
  if (!Array.isArray(payload.pages)) problems.push("pages: expected a list");
  else
    payload.pages.forEach((page, i) => {
      if (!record(page) || !text(page.id)) return void problems.push(`pages[${i}].id: expected text`);
      if (!Array.isArray(page.panels)) return void problems.push(`pages[${i}].panels: expected a list`);
      page.panels.forEach((panel, j) => {
        for (const field of ["scene", "alt", "en", "es"] as const)
          if (!record(panel) || !text(panel[field])) problems.push(`pages[${i}].panels[${j}].${field}: expected text`);
      });
    });
  return problems.length ? { ok: false, problems } : { ok: true, chapter: payload as unknown as Chapter };
}
