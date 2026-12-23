import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { POST } from "../app/api/release/route";
import { library } from "../components/library";
import { sampleEntries } from "../lib/content";
import { checkRelease, mapEntry, parseRelease, type Release } from "../lib/release";

const none: Release = { changes: [], adapters: [] };
const get = (id: string) => sampleEntries.find((e) => e.sys.id === id)!;

describe("release check", () => {
  it("passes the content that is live today", () => {
    expect(checkRelease(sampleEntries, none)).toMatchObject({ canShip: true, version: "2.4.0", level: "none" });
  });

  it("blocks a renamed prop on every surface that shows a plan card", () => {
    const r = checkRelease(sampleEntries, { changes: ["rename-price"], adapters: [] });
    expect(r).toMatchObject({ canShip: false, version: "3.0.0", broken: 2 });
    expect(r.surfaces.sort()).toEqual(["Account portal", "Checkout", "Marketing site"]);
  });

  it("ships as a minor once the adapter keeps old content working", () => {
    const release: Release = { changes: ["rename-price"], adapters: ["rename-price"] };
    expect(checkRelease(sampleEntries, release)).toMatchObject({ canShip: true, version: "2.5.0" });
    expect(mapEntry(get("plan-home"), release).props.monthlyPrice).toBe("$19 a month");
    expect(checkRelease(sampleEntries, release).notes[0]).toContain("Deprecated");
  });

  it("finds only the entry that lacks the newly required field", () => {
    const r = checkRelease(sampleEntries, { changes: ["require-image-alt"], adapters: [] });
    expect(r.problems.map((p) => p.entryId)).toEqual(["hero-portal"]);
  });

  it("maps a removed tone to info with the adapter and flags it without", () => {
    expect(checkRelease(sampleEntries, { changes: ["remove-promo"], adapters: [] }).broken).toBe(1);
    expect(mapEntry(get("notice-offer"), { changes: ["remove-promo"], adapters: ["remove-promo"] }).props.tone).toBe("info");
  });

  it("calls a fix alone a patch", () => {
    expect(checkRelease(sampleEntries, { changes: ["fix-contrast"], adapters: [] }).version).toBe("2.4.1");
  });

  it("catches an editor clearing a required field", () => {
    const edited = { ...get("plan-basic"), fields: { planName: "Basic", price: "  " } };
    expect(mapEntry(edited, none).errors[0].reason).toBe("Required field price is empty");
  });

  it("renders every live entry through the library", () => {
    for (const e of sampleEntries) {
      const { component, props } = mapEntry(e, none);
      expect(renderToStaticMarkup(createElement(library[component], props))).toContain(props.heading ?? props.planName ?? props.message);
    }
  });

  it("answers the API and refuses unknown change ids", async () => {
    const call = (body: string) => POST(new Request("http://x/api/release", { method: "POST", body }));
    expect((await call('{"changes":["rename-price"],"adapters":[]}')).status).toBe(200);
    expect((await call('{"changes":["nope"],"adapters":[]}')).status).toBe(422);
    expect((await call("not json")).status).toBe(422);
    expect(parseRelease(null)).toBeNull();
  });
});
