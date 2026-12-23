import { describe, expect, it } from "vitest";
import { check, clientNote } from "../lib/checks";
import { drafts } from "../lib/content";
import { library } from "../lib/model";
import { fieldPath, loadPage } from "../lib/sources";
import { stress } from "../lib/stress";

const home = drafts[0];

describe("content adapters", () => {
  it.each(drafts)("gives the components identical props from both CMS formats for $slug", (draft) => {
    expect(loadPage("sanity", draft)).toEqual(loadPage("contentful", draft));
    for (const section of loadPage("sanity", draft).sections) {
      const block = draft.blocks.find((b) => b.id === section.id)!;
      expect(section.props).toEqual(block.values);
    }
  });

  it("maps every prop in the library to a field in both formats", () => {
    for (const prop of library.flatMap((s) => s.props)) {
      expect(fieldPath("sanity", prop.name)).toBeTruthy();
      expect(fieldPath("contentful", prop.name)).not.toContain("undefined");
    }
  });
});

describe("publish checks", () => {
  it("blocks the sample home page on missing alt text and a vague button", () => {
    const blockers = check(loadPage("sanity", home)).filter((f) => f.level === "blocker");
    expect(blockers.map((f) => f.prop)).toEqual(["imageAlt", "buttonLabel"]);
  });

  it("passes the pricing page", () => {
    expect(check(loadPage("contentful", drafts[1]))).toEqual([]);
  });

  it("reports long content and a missing image", () => {
    const found = check(loadPage("sanity", stress(drafts[1]))).map((f) => f.prop);
    expect(found).toContain("heading");
    expect(found).toContain("imageSrc");
  });

  it("writes the client note without field names", () => {
    const page = loadPage("sanity", home);
    const note = clientNote(page, check(page));
    expect(note).toContain("not ready to publish");
    expect(note).not.toContain("imageAlt");
  });
});
