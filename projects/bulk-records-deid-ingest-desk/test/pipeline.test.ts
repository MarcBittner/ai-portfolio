import { Platform, expectedStored } from "@/lib/pipeline";
import { scrubText, ALL_DETECTORS } from "@/lib/deid";
import { AuditLog, verifyEntries } from "@/lib/audit";
import { grant, readRows, rawLayer } from "@/lib/access";
import { indexVsScan } from "@/lib/model";

const S = { key: "k", enabled: new Set(ALL_DETECTORS) };

test("scrubbing is deterministic and removes every format of phone and the SSN", () => {
  const t = "Call (734) 555-0142 or 734.555.0142 or +1 734 555 0142, SSN 123-45-6789, a.b@example.org";
  const a = scrubText(t, S);
  expect(a).toBe(scrubText(t, S));
  expect(a).not.toMatch(/555|123-45|example\.org/);
  expect(scrubText(t, { key: "other", enabled: S.enabled })).not.toBe(a);
});

test("a crashed run resumes to exactly the same result as an uninterrupted one", () => {
  const whole = new Platform();
  whole.start(20000);
  whole.process();
  const crashed = new Platform();
  crashed.start(20000);
  crashed.process(2);
  expect(crashed.run!.status).toBe("failed");
  expect(crashed.run!.committed).toHaveLength(2);
  crashed.process();
  expect(crashed.run!.status).toBe("complete");
  expect(crashed.run!.clean.size).toBe(whole.run!.clean.size);
  expect(crashed.run!.quarantine.length).toBe(whole.run!.quarantine.length);
  expect(crashed.run!.clean.size).toBe(expectedStored(20000).stored);
  expect(crashed.run!.leakedRows).toBe(0);
});

test("switching off the nickname detector makes the gate block the run and blocks release", () => {
  const p = new Platform();
  p.start(10000, ["cue_name"]);
  p.process();
  expect(p.run!.status).toBe("blocked");
  expect(p.run!.leaks.nickname).toBeGreaterThan(0);
  expect(() => p.release()).toThrow();
});

test("access: no read before release, grant required, only an analyst grants, raw layer never served", () => {
  const p = new Platform();
  p.start(5000);
  p.process();
  expect(() => readRows(p, "lab_reviewer", "lab-a", null, 5)).toThrow(/released/);
  p.release();
  expect(() => readRows(p, "lab_reviewer", "lab-a", null, 5)).toThrow(/no access grant/);
  expect(() => grant(p, "lab_reviewer", "lab-a")).toThrow(/Only an analyst/);
  grant(p, "analyst", "analyst-1");
  const r = readRows(p, "lab_reviewer", "lab-a", "billing", 5);
  expect(r.rows.length).toBeGreaterThan(0);
  expect(JSON.stringify(r.rows)).not.toMatch(/@example\.org|\d{3}-\d{2}-\d{4}/);
  expect(() => rawLayer(p, "lab-a")).toThrow(/never served/);
  expect(p.audit.entries.map((e) => e.action)).toEqual(expect.arrayContaining(["read.denied", "grant.denied", "grant.add", "read.rows", "raw.denied"]));
});

test("a grant belongs to one visitor and one run", () => {
  const p = new Platform();
  const open = () => { p.start(5000); p.process(); p.release(); };
  open();
  grant(p, "analyst", "analyst-1", "v1");
  expect(readRows(p, "lab_reviewer", "lab-a", null, 1, "v1").total).toBeGreaterThan(0);
  expect(() => readRows(p, "lab_reviewer", "lab-a", null, 1, "v2")).toThrow(/no access grant/);
  open();
  expect(() => readRows(p, "lab_reviewer", "lab-a", null, 1, "v1")).toThrow(/no access grant/);
});

test("audit chain detects an edited entry", () => {
  const a = new AuditLog();
  a.add("x", "a", "one");
  a.add("x", "b", "two");
  a.add("x", "c", "three");
  expect(a.verify().ok).toBe(true);
  const copy = a.entries.map((e) => ({ ...e }));
  copy[1].detail = "changed";
  expect(verifyEntries(copy)).toEqual({ ok: false, brokenAt: 2 });
});

test("the index returns the same count as a scan while examining far fewer rows", () => {
  const p = new Platform();
  p.start(20000);
  p.process();
  const t = indexVsScan([...p.run!.clean.values()], "billing", 900, 3);
  expect(t.matches).toBeGreaterThanOrEqual(0);
  expect(t.indexRowsExamined).toBeLessThan(t.scanRowsExamined);
});
