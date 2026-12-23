import { PageSpec, addOnMargin, lowestPrice, marginPct, money, type Guardrails } from "./domain.js";
import { render } from "./render.js";

export interface Check { id: string; name: string; ok: boolean; detail: string }

export const BANNED = /\b(cures?|treats?|heals?|insomnia|anxiety|depression|guaranteed (sleep|results)|clinically proven|fda[- ]approved|miracle)\b/i;
export const PAGE_BUDGET_BYTES = 4096;
const STEPS = ["lander", "checkout", "upsell", "downsell"];

export function checkRelease(draft: unknown, live: PageSpec, g: Guardrails): Check[] {
  const parsed = PageSpec.safeParse(draft);
  if (!parsed.success) {
    const issue = parsed.error.issues[0];
    return [{ id: "schema", name: "Page matches the schema", ok: false, detail: `${issue.path.join(".") || "page"}: ${issue.message}` }];
  }
  const page = parsed.data;
  const html = render(page);
  const checks: Check[] = [{ id: "schema", name: "Page matches the schema", ok: true, detail: "All fields present and within length limits" }];
  const add = (id: string, name: string, ok: boolean, detail: string) => checks.push({ id, name, ok, detail });

  const claim = [page.headline, page.subhead, ...page.bullets, page.cta, page.upsell_title].join(" \n ").match(BANNED);
  add("claims", "No health claims the product cannot make", !claim, claim ? `Remove “${claim[0]}”` : "No banned wording found");

  const pct = marginPct(page.price_cents);
  const floor = lowestPrice({ ...g, max_price_change_pct: 100 }, live.price_cents);
  add("margin", "Margin stays above your floor", pct >= g.min_margin_pct && addOnMargin(page.upsell_price_cents) > 0,
    addOnMargin(page.upsell_price_cents) <= 0 ? "The upsell loses money" :
      `${pct.toFixed(1)}% margin at ${money(page.price_cents)}, floor is ${g.min_margin_pct}%` + (pct < g.min_margin_pct ? `. Lowest passing price is ${money(floor)}` : ""));

  const change = ((page.price_cents - live.price_cents) / live.price_cents) * 100;
  add("price_step", "Price change is within your limit", Math.abs(change) <= g.max_price_change_pct,
    `${change >= 0 ? "+" : ""}${change.toFixed(1)}% against live, limit is ${g.max_price_change_pct}%`);

  const missing = STEPS.filter((s) => !html.includes(`data-step="${s}"`));
  const terms = /no subscription|renews|cancel/i.test(page.terms);
  add("render", "Funnel renders every step and states the terms", !missing.length && terms,
    missing.length ? `Missing steps: ${missing.join(", ")}` : terms ? "Lander, checkout, upsell and downsell rendered with terms" : "Say whether it renews, next to the price");

  const bytes = Buffer.byteLength(html);
  add("weight", "Page stays within the size budget", bytes <= PAGE_BUDGET_BYTES, `${bytes} of ${PAGE_BUDGET_BYTES} bytes`);
  return checks;
}

export const passed = (checks: Check[]) => checks.every((c) => c.ok);
