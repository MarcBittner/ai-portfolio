import { beforeAll, expect, test } from "vitest";
import { judgeFix } from "../src/core/note.ts";
import type { Result } from "../src/core/types.ts";
import { cell, check, fixedSample, sample, state } from "./helpers.ts";

let before: Result;
beforeAll(async () => { before = await check(sample()); });

const planted = [
  "function search_customers",
  "query app/api/invoices/[id]/route.ts",
  "table customers",
  "table pet_photos",
  "table reminders",
  "view invoice_totals",
];

test("finds the six planted faults and nothing else, each with a row of Salon B", () => {
  expect(before.findings.map((f) => `${f.kind} ${f.object}`).sort()).toEqual(planted);
  expect(before.counts.reached).toBe(6);
  for (const finding of before.findings) {
    expect(JSON.stringify(finding.row)).toMatch(/bbbbbbbb-|Salon B/);
    expect(finding.sql).not.toBe("");
    expect(finding.fix?.lines).toBeGreaterThan(0);
  }
});

test("names the line that allowed each one", () => {
  const place = (object: string) => before.findings.find((f) => f.object === object)?.place;
  expect(place("customers")?.text).toContain('create policy "customers_read"');
  expect(place("customers")?.file).toMatch(/customers_and_pets\.sql$/);
  expect(place("reminders")?.text).toContain('create policy "reminders_add"');
  expect(place("search_customers")?.text).toContain("create function search_customers");
});

test("the decoys stay quiet and are never called safe", () => {
  expect(before.objects.find((o) => o.name === "service_areas")?.asks).toBe(true);
  expect(state(before, "service_areas", "member.read")).toBe("unchecked");
  const query = (file: string) => before.queries.find((q) => q.file === file);
  expect(query("app/api/payments/[id]/route.ts")?.state).toBe("apart");
  expect(query("app/api/appointments/[id]/route.ts")?.state).toBe("unchecked");
  expect(query("app/api/appointments/[id]/route.ts")?.reason).toContain("line 10");
  expect(query("lib/stats.ts")?.state).toBe("unread");
});

test("a table that nobody can write to is not called safe", () => {
  expect(state(before, "audit_events", "member.read")).toBe("apart");
  expect(state(before, "audit_events", "member.add")).toBe("nobody");
});

test("the fixed sample gives zero findings with the same number of attempts", async () => {
  const after = await check(fixedSample());
  expect(after.findings).toEqual([]);
  expect(after.counts).toEqual({ ...before.counts, reached: 0 });
});

test("the suggested policy is accepted, and one that locks everyone out is refused", async () => {
  const finding = before.findings.find((f) => f.object === "customers")!;
  expect(cell(before, "customers", "member.read").own).toEqual({ seen: 3, of: 3 });

  const good = await check(sample(), { fix: finding.fix!.text });
  expect(judgeFix(finding, before, good)).toMatchObject({ fixed: true });
  expect(judgeFix(finding, before, good).text).toContain("Salon A still sees its own 3 of 3 customers");

  const strict = finding.fix!.text.replace(/using \(.*\);/, "using (false);");
  const refused = judgeFix(finding, before, await check(sample(), { fix: strict }));
  expect(refused.fixed).toBe(false);
  expect(refused.text).toContain("Salon A lost its own rows");
});

test("all suggested fixes together leave nothing reached", async () => {
  const files = sample();
  for (const f of before.findings) if (f.fix?.kind === "code") files[f.fix.file!] = f.fix.text;
  const fix = before.findings.filter((f) => f.fix?.kind === "sql").map((f) => f.fix!.text).join("\n");
  const after = await check(files, { fix });
  expect(after.failures).toEqual([]);
  expect(after.findings).toEqual([]);
});

test("names what nothing reaches", () => {
  const { files, packages, exports, tables, lines } = before.unreached;
  expect(files.every((f) => f.file.startsWith("app/(old)/dashboard-v1/"))).toBe(true);
  expect(files).toHaveLength(11);
  expect(lines).toBe(files.reduce((sum, f) => sum + f.lines, 0));
  expect(packages.map((p) => p.name)).toEqual(["axios", "framer-motion", "lodash", "recharts"]);
  expect(exports.map((e) => e.name).sort()).toEqual(["addTax", "weekOf"]);
  expect(tables.map((t) => t.name)).toEqual(["audit_events"]);
});
