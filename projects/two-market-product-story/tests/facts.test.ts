import { readFileSync, readdirSync } from "node:fs";
import { describe, expect, it } from "vitest";
import de from "../src/markets/de.json";
import us from "../src/markets/us.json";

// The built pages, as a search engine reads them.
const page = (path: string) => readFileSync(`dist/${path}index.html`, "utf8");
const visible = (html: string) => html.slice(html.indexOf("<body>")).replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");

describe.each([["US", "", us, "USD", "$"], ["DE", "de/", de, "EUR", "€"]] as const)("product facts, %s", (_n, path, m, currency, sign) => {
  const html = page(path);
  const ld = JSON.parse(html.match(/<script type="application\/ld\+json" id="ld">(.*?)<\/script>/s)![1]!);
  const text = visible(html);

  it("has one Product entry that says what the page says", () => {
    expect(html.match(/application\/ld\+json/g)).toHaveLength(1);
    expect(ld["@type"]).toBe("Product");
    expect(ld.description).toBe(m.description);
    expect(ld.offers.priceCurrency).toBe(currency);
    expect(m.price).toContain(String(ld.offers.price));
    expect(m.price).toContain(sign);
    expect(text).toContain(m.price);
    expect(text).toContain(m["price.note"]);
    expect(ld.offers.priceSpecification.valueAddedTaxIncluded).toBe(currency === "EUR");
    expect(ld.weight.value).toBeGreaterThan(700);
    expect(ld.weight.value).toBeLessThan(720);
    expect(ld.offers.availabilityStarts).toBe("2027-03-05");
    expect(text).toContain(m.ships);
  });

  it("is readable without script", () => {
    for (const key of ["tagline", "dial.body", "inside.body", "home.body", "part.battery"] as const) expect(text).toContain(m[key]);
    expect(text).not.toMatch(/\b(undefined|null|NaN)\b/);
  });
});

it("uses no gradient anywhere", () => {
  const files = readdirSync("src", { recursive: true, withFileTypes: true }).filter((f) => f.isFile() && /\.(ts|css|json)$/.test(f.name));
  for (const f of files) expect(readFileSync(`${f.parentPath}/${f.name}`, "utf8"), f.name).not.toMatch(/gradient/i);
});
