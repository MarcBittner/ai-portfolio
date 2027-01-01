// The expected values were worked out by hand from the sample files before the code existed.
import { PGlite } from "@electric-sql/pglite";
import { beforeAll, describe, expect, it } from "vitest";
import { applyEdits } from "../src/core/manifests.ts";
import { rehearse, type Report } from "../src/core/rehearse.ts";
import type { Bundle } from "../src/core/types.ts";
import { SAMPLES } from "../src/sample/index.ts";

let pg: PGlite;
beforeAll(async () => {
  pg = await PGlite.create();
});

const sample = (id = "4.8.0"): Bundle => ({ ...SAMPLES.find((s) => s.id === id)!.bundle });
const run = (b: Bundle) => rehearse(pg, b);
const fixAll = (b: Bundle, r: Report): Bundle => ({
  ...b,
  candidate: applyEdits(b.candidate, r.findings.flatMap((f) => f.fix?.edits ?? [])),
});

describe("4.8.0 as delivered", () => {
  let r: Report;
  beforeAll(async () => {
    r = await run(sample());
  });

  it("walks the sync in Argo CD order", () => {
    expect(r.steps.map((s) => s.label)).toEqual(["PreSync", "Wave 0", "Wave 1", "Wave 2", "Wave 3", "PostSync"]);
  });

  it("stops at wave 2, after the migration, with no way back", () => {
    expect(r.verdict).toMatchObject({ go: false, case: "stranded" });
    expect(r.stop).toBe(3);
    expect(r.steps.map((s) => s.arrival)).toEqual(["ok", "ok", "ok", "stops", "not reached", "not reached"]);
    expect(r.steps.map((s) => s.back.ok)).toEqual([false, false, false, false, false, false]);
  });

  it("names the five statements of 4.7.2 that PostgreSQL refuses", () => {
    expect(r.steps[3].back.failures.map((f) => `${f.workload}: ${f.query}`)).toEqual([
      "intel-api: list indicators that still count",
      "intel-api: show the score of an indicator",
      "feed-worker: store an indicator",
      "feed-worker: extend an indicator seen again",
      "nightly-export: export indicators that still count",
    ]);
    expect(r.steps[3].back.failures[0].error).toContain('column "expires_at" does not exist');
  });

  it("counts the scores that a rollback cannot restore", () => {
    expect(r.db.lost).toEqual([{ what: "indicators.source_score", rows: 3 }]);
  });

  it("sees that old pods fail as soon as the migration has run, before any stop", () => {
    const worker = r.workloads.indexOf("feed-worker");
    expect(r.steps[0].cells[worker]).toMatchObject({ runs: ["4.7.2"], state: "broken" });
    expect(r.steps[2].cells[r.workloads.indexOf("intel-api")]).toMatchObject({ runs: ["4.7.2", "4.8.0"], state: "broken" });
  });

  it("finds four faults of the destination and where they sit", () => {
    expect(r.findings.map((f) => [f.kind, f.step, f.object, f.line])).toEqual([
      ["stop", 3, "Deployment feed-worker", 128],
      ["leaves", 1, "ServiceAccount triage-assistant", 18],
      ["leaves", 4, "Deployment triage-assistant", 102],
      ["leaves", 4, "Deployment triage-assistant", 104],
    ]);
  });

  it("still holds when the manifests are right: nothing stops it, but nothing leads back", async () => {
    const fixed = await run(fixAll(sample(), r));
    expect(fixed.findings).toEqual([]);
    expect(fixed.stop).toBeNull();
    expect(fixed.verdict).toMatchObject({ go: false, case: "no way back" });
    // nightly-export is not part of the release and would fail every night from now on
    expect(fixed.steps.at(-1)!.cells[fixed.workloads.indexOf("nightly-export")].state).toBe("broken");
  });
});

describe("a stop is only as bad as where it happens", () => {
  it("is safe when the migration job itself cannot start", async () => {
    const b = sample();
    b.destination = b.destination.replace("  - { repository: hub/flyway, tag: 4.8.0, signed: true }\n", "");
    const r = await run(b);
    expect(r.stop).toBe(0);
    expect(r.verdict.case).toBe("safe stop");
    expect(r.steps[0].back.ok).toBe(true);
  });

  it("is safe when there is no migration", async () => {
    const r = await run({ ...sample(), migrations: "", candidateQueries: "" });
    expect(r.stop).toBe(3);
    expect(r.verdict.case).toBe("safe stop");
  });

  it("keeps the files before a failing one, as Flyway does", async () => {
    const b = sample();
    b.migrations = `-- file: V42__a.sql
ALTER TABLE feeds RENAME COLUMN name TO title;
-- file: V43__b.sql
ALTER TABLE indicators DROP COLUMN kind;
ALTER TABLE indicators ADD COLUMN owner text NOT NULL;`;
    const r = await run(b);
    expect(r.stop).toBe(0);
    expect(r.db.migrationError).toMatchObject({ file: "V43__b.sql", line: 5 });
    expect(r.verdict.case).toBe("stranded");
    expect(r.steps[0].back.failures.map((f) => f.query)).toEqual(["list feeds"]);
  });
});

describe("4.7.3, the harmless patch", () => {
  it("would arrive, but the old image has left the registry", async () => {
    const r = await run(sample("4.7.3"));
    expect(r.findings).toEqual([]);
    expect(r.verdict.case).toBe("no way back");
    expect(r.steps.map((s) => s.back.ok)).toEqual([true, true, false, false, false]);
    expect(r.steps[2].back.missingImages).toEqual(["hub/intel-api:4.7.2"]);
    expect(r.steps[2].back.failures).toEqual([]);
  });

  it("goes once the old image is there again", async () => {
    const b = sample("4.7.3");
    b.destination = b.destination.replace("images:\n", "images:\n  - { repository: hub/intel-api, tag: 4.7.2, signed: true }\n");
    const r = await run(b);
    expect(r.verdict).toMatchObject({ go: true, case: "go" });
  });
});

describe("rules of the sync", () => {
  it("refuses a PreSync job that reads a ConfigMap of a later wave", async () => {
    const b = sample();
    b.candidate = b.candidate.replace("            - secretRef:\n                name: hub-database\n---\n# Source: indicator-hub/templates/smoke.yaml",
      "            - configMapRef:\n                name: new-settings\n---\n# Source: indicator-hub/templates/smoke.yaml") +
      "\n---\napiVersion: v1\nkind: ConfigMap\nmetadata:\n  name: new-settings\n";
    const r = await run(b);
    expect(r.stop).toBe(0);
    expect(r.findings[0].title).toContain("new-settings");
    expect(r.findings[0].why).toContain("Wave 0");
  });

  it("takes old pods away first when the strategy is Recreate", async () => {
    const b = sample();
    b.candidate = b.candidate.replace("  replicas: 2\n  selector:\n    matchLabels:\n      app: intel-api", "  strategy: { type: Recreate }\n  replicas: 2\n  selector:\n    matchLabels:\n      app: intel-api");
    const r = await run(b);
    expect(r.steps[2].cells[r.workloads.indexOf("intel-api")]).toMatchObject({ runs: ["4.8.0"], state: "ok" });
  });

  it("does not blame the release for a query that failed before it", async () => {
    const b = sample();
    b.runningQueries += "\n-- intel-api: read a table that is gone\nSELECT * FROM old_things;\n";
    const r = await run(b);
    expect(r.steps[3].back.failures).toHaveLength(5);
    expect(r.notes.join(" ")).toContain("read a table that is gone");
  });

  it("refuses an unsigned image, a closed host and a wrong region", async () => {
    const b = sample();
    b.destination = b.destination.replace("hub/intel-api, tag: 4.8.0, signed: true", "hub/intel-api, tag: 4.8.0, signed: false");
    b.candidate = b.candidate.replace("https://sqs.us-gov-west-1.amazonaws.com", "https://sqs.us-east-1.amazonaws.com")
      .replace("              value: example.text-large-v3", "              value: example.text-small-v3\n            - name: LOOKUP\n              value: https://lookup.example.com/v1");
    const r = await run(b);
    const titles = r.findings.map((f) => f.title).join("\n");
    expect(titles).toContain("is not signed");
    expect(titles).toContain("lookup.example.com");
    expect(titles).toContain("sqs.us-east-1.amazonaws.com");
    expect(titles).toContain("not approved");
  });
});

describe("no GO without proof", () => {
  const ready = async (): Promise<Bundle> => {
    const b = fixAll(sample(), await run(sample()));
    return { ...b, migrations: "ALTER TABLE indicators RENAME COLUMN expires_at TO valid_until; ALTER TABLE indicators ADD COLUMN handling text; CREATE TABLE triage_notes (indicator_id integer, note text);" };
  };

  it("holds when no SQL of the running release is listed", async () => {
    const r = await run({ ...(await ready()), runningQueries: "" });
    expect(r.verdict).toMatchObject({ go: false, case: "not proven" });
  });

  it("does not call a stop safe when the way back is not proven", async () => {
    const r = await run({ ...sample(), migrations: (await ready()).migrations, runningQueries: "" });
    expect(r.stop).toBe(3);
    expect(r.verdict).toMatchObject({ go: false, case: "not proven" });
  });

  it("counts failing SQL even when its workload name is mistyped", async () => {
    const b = await ready();
    const r = await run({ ...b, runningQueries: "-- intel_api: list\nSELECT expires_at FROM indicators;\n-- feed-worker: read\nSELECT 1;" });
    expect(r.verdict).toMatchObject({ go: false, case: "no way back" });
  });

  it("holds when the destination file does not list its images", async () => {
    const b = sample("4.7.3");
    const r = await run({ ...b, destination: "name: X\npartition: aws-us-gov\n" });
    expect(r.verdict).toMatchObject({ go: false, case: "not proven" });
  });

  it("names the workloads whose SQL is missing in the answer itself", async () => {
    const b = sample("4.7.3");
    b.destination = b.destination.replace("images:\n", "images:\n  - { repository: hub/intel-api, tag: 4.7.2, signed: true }\n");
    b.runningQueries = b.runningQueries.slice(0, b.runningQueries.indexOf("-- nightly-export"));
    const r = await run(b);
    expect(r.verdict.go).toBe(true);
    expect(r.verdict.reason).toContain("nightly-export");
  });
});

describe("what does and does not hold up a sync", () => {
  it("does not wait for the pods of a CronJob", async () => {
    const b = sample();
    b.candidate = applyEdits(b.candidate, (await run(b)).findings.flatMap((f) => f.fix?.edits ?? [])).replace("hub/nightly-export:2.3.1", "hub/nightly-export:2.4.0");
    const r = await run(b);
    expect(r.stop).toBeNull();
    expect(r.findings).toMatchObject([{ kind: "leaves", object: "CronJob nightly-export" }]);
    const col = r.workloads.indexOf("nightly-export");
    expect(r.steps.map((s) => s.cells[col].runs)).toEqual([["4.7.2"], ["4.7.2"], ["4.7.2"], [], [], []]);
  });

  it("knows that Recreate has already taken the old pods away when the new ones cannot start", async () => {
    const b = sample();
    b.candidate = b.candidate.replace("  replicas: 2\n  selector:\n    matchLabels:\n      app: feed-worker", "  strategy: { type: Recreate }\n  replicas: 2\n  selector:\n    matchLabels:\n      app: feed-worker");
    const r = await run(b);
    expect(r.steps[3].cells[r.workloads.indexOf("feed-worker")]).toMatchObject({ runs: [], blocked: true });
  });

  it.each(["email-smtp.us-east-1.amazonaws.com", "https://user:word@sqs.us-east-1.amazonaws.com/q", "db.x1.us-east-1.rds.amazonaws.com:5432"])("sees the commercial host in %s", async (host) => {
    const b = sample();
    b.candidate = b.candidate.replace("https://sqs.us-gov-west-1.amazonaws.com/444455556666/feed-items", host);
    const r = await run(b);
    expect(r.findings.some((f) => f.found.includes(host) && f.fix)).toBe(true);
  });
});

describe("the reader's own input", () => {
  it.each([
    ["candidate", "kind: [", "not valid YAML"],
    ["candidate", "", "No Kubernetes objects"],
    ["candidate", "just text", "needs a kind"],
    ["schema", "CREATE TABLE (", "syntax error"],
    ["runningQueries", "SELECT 1", "which workload"],
    ["migrations", "COMMIT;", "cannot be rehearsed"],
    ["destination", "- a", "destination"],
  ] as const)("explains a bad %s file (%s)", async (file, text, message) => {
    await expect(run({ ...sample(), [file]: text })).rejects.toMatchObject({ name: "InputError", file, message: expect.stringContaining(message) });
  });

  it("says what it did not check when a list is missing", async () => {
    const b = sample();
    b.destination = "name: X\npartition: aws-us-gov\n";
    const r = await run(b);
    expect(r.unchecked.length).toBeGreaterThan(3);
  });

  it("can be used again after an error", async () => {
    await run({ ...sample(), schema: "nonsense" }).catch(() => undefined);
    expect((await run(sample())).stop).toBe(3);
  });
});
