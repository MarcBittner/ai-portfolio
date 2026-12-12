import { answer } from "@/lib/ask";
import { BUNDLES, GUIDED_QUESTIONS, KEY, bundleDemo } from "@/lib/corpus";
import { VARIANTS, extractAll, extractTerm, verify } from "@/lib/extract";
import { makeScan, repair } from "@/lib/ocr";
import { redact } from "@/lib/redact";
import { Index } from "@/lib/retrieval";
import { BY_KEY } from "@/lib/terms";

const index = new Index(bundleDemo());
const flat = (s: string) => s.split(/\s+/).join(" ");

describe("ocr", () => {
  test("scan round trip recovers text and keeps numbers", () => {
    const src = "The Term of this Lease shall be 45 years.\n\nground rent is $1,010 per acre per year. The Landowner shall own the more room for solar power on the floor of the lessor.";
    const { text, info } = repair(makeScan(src, 1));
    expect(info.rotation).toBe(90);
    expect(info.repaired_chars).toBeGreaterThan(0);
    expect(flat(text)).toContain("$1,010 per acre per year");
  });

  test.each([1, 2, 3])("every rotation is detected (%i quarter turns)", (turns) => {
    const { text, info } = repair(makeScan("The tenant shall pay rent to the landowner and the lease is in force.", turns));
    expect(info.rotation).toBe(turns * 90);
    expect(flat(text)).toContain("tenant shall pay rent");
  });

  test("without repair a scan is unreadable", () => {
    const { text } = repair(makeScan("ground rent is $1,010 per acre per year", 1), false);
    expect(flat(text)).not.toContain("ground rent");
  });
});

describe("redaction", () => {
  test("PII is gone before anything is indexed", () => {
    const blob = [...index.docs.values()].flatMap((d) => d.pages.map((p) => p.text)).join(" ") + index.chunks.map((c) => c.text).join(" ");
    for (const raw of ["412-55-9087", "(555) 013-4477", "landowner.contact@example.com", "4471029983"]) expect(blob).not.toContain(raw);
    for (const tag of ["[SSN]", "[PHONE]", "[EMAIL]", "[ACCT]"]) expect(blob).toContain(tag);
  });

  test("counts", () => {
    const r = redact("call 555-123-4567 or a@b.co, ssn 123-45-6789");
    expect(r.counts).toEqual({ SSN: 1, PHONE: 1, EMAIL: 1 });
    expect(r.text).not.toContain("123-45");
  });
});

describe("extraction", () => {
  test("every found claim cites text that exists at the stated span", () => {
    const found = extractAll(index).filter((c) => c.status === "found");
    expect(found.length).toBeGreaterThanOrEqual(12);
    for (const c of found) {
      expect(index.docs.get(c.doc!)!.pages[c.page! - 1].text.slice(c.start, c.end)).toBe(c.quote);
      expect(verify(index, { doc: c.doc!, page: c.page!, start: c.start!, end: c.end!, quote: c.quote!, raw: c.quote! })).toBe(true);
    }
  });

  test("a tampered citation fails verification", () => {
    const c = extractTerm(index, BY_KEY.ppa_price);
    const ok = { doc: c.doc!, page: c.page!, start: c.start!, end: c.end!, quote: c.quote!, raw: c.quote! };
    expect(verify(index, ok)).toBe(true);
    expect(verify(index, { ...ok, start: ok.start + 1 })).toBe(false);
    expect(verify(index, { ...ok, page: 99 })).toBe(false);
  });

  test("values match the answer key", () => {
    const got = new Map(extractAll(index).map((c) => [c.term, c]));
    for (const [key, k] of Object.entries(KEY)) {
      const c = got.get(key)!;
      if (k.value === null || k.unreadable) {
        expect(["not_found", "review"]).toContain(c.status);
        expect(c.value).toBeNull();
      } else expect([c.value, c.doc, c.page]).toEqual([k.value, k.doc, k.page]);
    }
  });

  test("amendment chain takes the latest and lists what it replaced", () => {
    const c = extractTerm(index, BY_KEY.ground_rent);
    expect([c.value, c.doc, c.scan]).toEqual(["$1,010", "D3", true]);
    expect(c.supersedes!.map((s) => s.value)).toEqual(["$850", "$925"]);
  });

  test("an unreadable amendment clause routes instead of returning the stale value", () => {
    const c = extractTerm(index, BY_KEY.lease_term);
    expect(c.status).toBe("review");
    expect(c.value).toBeNull();
    expect(c.reason).toContain("40 years");
    expect(c.reason).toContain("cannot be read");
    expect(extractTerm(index, BY_KEY.lease_term, VARIANTS.no_unreadable_check).value).toBe("40 years");
  });

  test("the decoy email is not a source", () => {
    const c = extractTerm(index, BY_KEY.ground_rent);
    expect(c.doc).not.toBe("D8");
    expect(JSON.stringify(c)).not.toContain("$900");
  });

  test("absent terms never return a value", () => {
    for (const key of ["purchase_option", "ppa_curtailment_cap", "decommissioning_bond", "ic_withdrawal_penalty"]) {
      const c = extractTerm(index, BY_KEY[key]);
      expect(c.status).toBe("not_found");
      expect(c.value).toBeNull();
    }
  });

  test("without OCR repair scanned terms go stale", () => {
    const ix = new Index(bundleDemo(), false);
    expect(extractTerm(ix, BY_KEY.ground_rent, VARIANTS.no_ocr_repair).value).toBe("$925");
  });
});

describe("retrieval", () => {
  test("scoped to document types", () => {
    const hits = index.search("ground rent per acre", ["ppa"], 10);
    expect(hits.length).toBeGreaterThan(0);
    expect(hits.every((h) => h.chunk.dtype === "ppa")).toBe(true);
  });

  test("hybrid ranking puts the governing amendment page first for rent", () => {
    const top = index.search("ground rent per acre per year", ["ground_lease", "lease_amendment"], 3);
    expect(top.some((h) => h.chunk.doc === "D3" && h.chunk.page === 1)).toBe(true);
    expect(top[0].bm25).toBeGreaterThan(0);
  });

  test("tenant corpora are separate", () => {
    const other = new Index(BUNDLES["other-fund"]());
    expect(index.chunks.some((c) => c.text.includes("Nightjar"))).toBe(false);
    expect(other.chunks.some((c) => c.text.includes("Sunfield"))).toBe(false);
    expect(other.chunks.some((c) => /\$1 per acre/.test(c.text))).toBe(true);
  });
});

describe("ask", () => {
  const answers: Record<number, string> = { 0: "$1,010", 1: "120 MW", 2: "$38.50/MWh" };
  test.each([0, 1, 2])("answerable question %i answers with a citation", (i) => {
    const r = answer(index, GUIDED_QUESTIONS[i]);
    expect(r.verdict).toBe("answered");
    expect(r.answer).toBe(answers[i]);
    expect(index.docs.get(r.doc!)!.pages[r.page! - 1].text.slice(r.start, r.end)).toBe(r.quote);
  });

  test.each([3, 4])("unanswerable question %i abstains", (i) => {
    const r = answer(index, GUIDED_QUESTIONS[i]);
    expect(r.verdict).toBe("abstain");
    expect(r.answer).toBeUndefined();
    expect(r.reason).toBeTruthy();
  });

  test("free text answers when covered and abstains when not", () => {
    const ok = answer(index, "What is recorded in Book 388 in favor of Prairie Credit Bank?");
    expect(ok.verdict).toBe("answered");
    expect(ok.answer).toContain("Prairie Credit Bank");
    expect(ok.page).toBe(2);
    const no = answer(index, "What is the wetlands mitigation ratio?");
    expect(no.verdict).toBe("abstain");
    expect(no.reason).toContain("wetland");
  });

  test("PII in a question is redacted", () => {
    expect(answer(index, "Is 412-55-9087 the landowner?").question).not.toContain("412-55");
  });
});
