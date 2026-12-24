import { strFromU8, unzipSync } from "fflate";
import { describe, expect, it } from "vitest";
import { trackedDocx } from "@/lib/docx";
import { numbers } from "@/lib/engine/numbering";
import { render } from "@/lib/engine/refs";
import type { Doc } from "@/lib/engine/types";
import { seedVersions } from "@/lib/seed";

const squash = (s: string) => s.replace(/&quot;/g, '"').replace(/&amp;/g, "&").replace(/\s+/g, " ").trim();
const plain = (d: Doc) => squash(d.map((c) => [numbers(d).get(c.id), c.heading, render(c.text, numbers(d))].filter(Boolean).join(" ")).join(" "));
/** What Word shows after Accept All or Reject All. */
const settle = (xml: string, drop: "ins" | "del") =>
  squash(xml.replace(new RegExp(`<w:${drop} [^>/]*>.*?</w:${drop}>`, "gs"), "").replace(/<w:tab\/>|<\/w:p>|<w:br\/>/g, " ").replace(/<[^>]+>/g, ""));

describe("the Word file", () => {
  it("gives the current version when all changes are accepted and the first draft when they are rejected", () => {
    const v = seedVersions();
    const last = v[3].doc.filter((c) => !c.text.startsWith("Neither party"));
    const xml = strFromU8(unzipSync(trackedDocx("T & Co", v[0].doc, last, new Date(0)))["word/document.xml"]).split("</w:p>").slice(1).join("</w:p>");
    expect(settle(xml, "del")).toBe(plain(last));
    expect(settle(xml, "ins")).toBe(plain(v[0].doc));
  });
});
