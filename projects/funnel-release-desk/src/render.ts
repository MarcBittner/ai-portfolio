import { readFileSync } from "node:fs";
import { Liquid } from "liquidjs";
import { DOWNSELL_PRICE, PRODUCT, money, type PageSpec } from "./domain.js";

const engine = new Liquid({ outputEscape: "escape", strictFilters: true, strictVariables: true });
engine.registerFilter("money", (c: number) => money(c));
const template = engine.parse(readFileSync("templates/page.liquid", "utf8"));

export const render = (page: PageSpec): string =>
  engine.renderSync(template, { page, product: PRODUCT, downsell_price_cents: DOWNSELL_PRICE }) as string;
