// @vitest-environment jsdom
import { describe, expect, it } from "vitest";
import { readFile, writeXliff } from "./files";
import { newLines } from "./check";

const XLIFF = `<?xml version="1.0" encoding="UTF-8"?>
<xliff version="1.2" xmlns="urn:oasis:names:tc:xliff:document:1.2">
  <file original="post.html" source-language="en-US" target-language="de" datatype="html"><body>
    <trans-unit id="a7"><source>Read the <g id="1">safety</g> notes<x id="2"/> &amp; go.</source><target state="needs-review-translation">Lies die <g id="1">Sicherheitshinweise</g><x id="2"/> &amp; los.</target></trans-unit>
    <trans-unit id="a8" translate="no"><source>ACME</source></trans-unit>
    <trans-unit id="a9"><source>No target yet.</source></trans-unit>
  </body></file>
</xliff>`;

describe("reading a file", () => {
  it("reads XLIFF 1.2, keeps inline tags as placeholders and takes the locale", () => {
    const r = readFile("job.xlf", XLIFF);
    expect(r.error).toBe("");
    expect(r.locale).toBe("de-DE");
    expect(r.pairs).toEqual([
      ["Read the {1}safety{/1} notes{2/} & go.", "Lies die {1}Sicherheitshinweise{/1}{2/} & los."],
      ["No target yet.", ""],
    ]);
  });
  it("reads two columns of text", () => {
    expect(readFile("pasted", "The attack failed.\tEl ataque falló.\n\nIt was slow.\tFue lento.").pairs).toEqual([
      ["The attack failed.", "El ataque falló."], ["It was slow.", "Fue lento."]]);
    expect(readFile("pasted", "source\ttarget\nHi there.\tHola.").pairs).toEqual([["Hi there.", "Hola."]]);
  });
  it("leaves commas and quotes in pasted text alone", () => {
    expect(readFile("pasted", '"Stop," it said.\t«Para», dijo.').pairs).toEqual([['"Stop," it said.', "«Para», dijo."]]);
    expect(readFile("pasted", "The attack, too, failed.").error).toMatch(/two columns/);
    expect(readFile("a.csv", 'source;target\n"a; b";c').pairs).toEqual([["a; b", "c"]]);
  });
  it("says what is wrong instead of guessing", () => {
    expect(readFile("a", "").error).toMatch(/empty/i);
    expect(readFile("a", "only one column").error).toMatch(/line 1/i);
    expect(readFile("a.xlf", "<xliff version='1.2'><file>").error).toMatch(/not valid XML/i);
    expect(readFile("a.xlf", "<xliff version='2.0' xmlns='urn:oasis:names:tc:xliff:document:2.0'/>").error).toMatch(/1\.2/);
    expect(readFile("a", Array(501).fill("a b\tc d").join("\n")).error).toMatch(/500/);
  });
});

describe("writing XLIFF", () => {
  const units = (xml: string) => [...new DOMParser().parseFromString(xml, "application/xml").querySelectorAll("trans-unit")];
  it("puts the tags back and marks what is final", () => {
    const { pairs } = readFile("job.xlf", XLIFF);
    const lines = newLines(pairs);
    lines[0] = { ...lines[0], target: "Lies die {1}KI-Sicherheitshinweise{/1}{2/} & los.", confirmed: true };
    const xml = writeXliff(lines, "de-DE", () => false, XLIFF);
    const [a, no, c] = units(xml);
    expect(a.querySelector("target")!.querySelector("g")!.textContent).toBe("KI-Sicherheitshinweise");
    expect(a.querySelector("target")!.querySelector("x")!.getAttribute("id")).toBe("2");
    expect(a.querySelector("target")!.getAttribute("state")).toBe("final");
    expect(no.querySelector("target")).toBeNull();
    expect(c.querySelector("target")!.getAttribute("state")).toBe("needs-translation");
  });
  it("does not call a line final while its question is open, and writes the kept reason", () => {
    const lines = newLines([["A <b>.", "Ein <b>."], ["B", "Be"]]);
    lines[0] = { ...lines[0], confirmed: true, kept: { "x\ny\nEin <b>.": "client wish", "x\ny\nold text": "stale" } };
    const xml = writeXliff(lines, "de-DE", (l) => l.id === 1);
    const [a, b] = units(xml);
    expect(a.querySelector("target")!.textContent).toBe("Ein <b>.");
    expect(a.querySelector("target")!.getAttribute("state")).toBe("needs-review-translation");
    expect([...a.querySelectorAll("note")].map((n) => n.textContent)).toEqual(["client wish"]);
    expect(b.querySelector("target")!.getAttribute("state")).toBe("needs-review-translation");
  });
});
