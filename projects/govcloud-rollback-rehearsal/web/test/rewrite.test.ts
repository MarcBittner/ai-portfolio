import { PGlite } from "@electric-sql/pglite";
import { beforeAll, describe, expect, it } from "vitest";
import { applyEdits } from "../src/core/manifests.ts";
import { rehearse } from "../src/core/rehearse.ts";
import { checkProposal, proposeByRules, type Proposal } from "../src/core/rewrite.ts";
import type { Bundle } from "../src/core/types.ts";
import { SAMPLES } from "../src/sample/index.ts";

let pg: PGlite;
beforeAll(async () => {
  pg = await PGlite.create();
});
const sample = (): Bundle => ({ ...SAMPLES[0].bundle });
const failed = async (b: Bundle, p: Proposal) => (await checkProposal(pg, b, p)).checks.filter((c) => c.ok === false).map((c) => c.id);

const TINY: Bundle = {
  running: "", candidate: "", destination: "",
  schema: "CREATE TABLE t (id integer PRIMARY KEY, a text NOT NULL, b integer); INSERT INTO t VALUES (1, 'x', 5), (2, 'y', NULL);",
  migrations: "ALTER TABLE t RENAME COLUMN a TO c;",
  runningQueries: "-- app: read\nSELECT a FROM t;\n-- app: add\nINSERT INTO t (id, a) VALUES (3, 'z');",
  candidateQueries: "-- app: read\nSELECT c FROM t;\n-- app: add\nINSERT INTO t (id, c) VALUES (4, 'w');",
};

describe("the rules' own rewrite", () => {
  it("turns 4.8.0 into a release that can go, with a way back at each step", async () => {
    const b = sample();
    const first = await rehearse(pg, b);
    const made = await proposeByRules(pg, b);
    if ("refused" in made) throw new Error(made.refused);
    expect((await checkProposal(pg, b, made)).checks.map((c) => c.ok)).toEqual(Array(8).fill(true));

    const only = await rehearse(pg, { ...b, migrations: made.expand });
    expect(only.verdict.case).toBe("safe stop");

    const candidate = applyEdits(b.candidate, first.findings.flatMap((f) => f.fix?.edits ?? []));
    const both = await rehearse(pg, { ...b, candidate, migrations: made.expand });
    expect(both.verdict).toMatchObject({ go: true, case: "go" });
    expect(both.steps.every((s) => s.back.ok && s.cells.every((c) => c.state !== "broken"))).toBe(true);
  });

  it("warns that the nightly export must move before the clean-up", async () => {
    const b = sample();
    const made = (await proposeByRules(pg, b)) as Proposal;
    const { blockers } = await checkProposal(pg, b, made);
    expect(blockers.map((f) => f.workload)).toContain("nightly-export");
  });

  it("keeps an index and a default on a renamed column", async () => {
    const made = (await proposeByRules(pg, sample())) as Proposal;
    expect(made.contract).toContain("indicators_expires_at_idx");
    expect(made.contract).toContain("SET DEFAULT");
  });

  it("leaves a harmless migration exactly as it is", async () => {
    const migrations = "CREATE TABLE extra (id integer);\n\nALTER TABLE t ADD COLUMN d text;";
    const made = (await proposeByRules(pg, { ...TINY, migrations, candidateQueries: "" })) as Proposal;
    expect(made.expand.trim()).toBe(migrations);
    expect(made.contract).toBe("");
  });

  it("keeps the old name of a renamed table as a view", async () => {
    const b = { ...TINY, migrations: "ALTER TABLE t RENAME TO t2;", candidateQueries: "-- app: read\nSELECT a FROM t2;" };
    const made = (await proposeByRules(pg, b)) as Proposal;
    expect(made.expand).toContain("CREATE VIEW t AS");
    expect(await failed(b, made)).toEqual([]);
  });

  it.each([
    ["a changed type", "ALTER TABLE t ALTER COLUMN a TYPE integer USING length(a);", "-- app: read\nSELECT upper(a) FROM t;", "type"],
    ["a value it cannot guess", "ALTER TABLE t ADD COLUMN d text; UPDATE t SET d = a; ALTER TABLE t ALTER COLUMN d SET NOT NULL;", TINY.runningQueries, "value"],
  ])("says no to %s", async (_n, migrations, runningQueries, word) => {
    const made = await proposeByRules(pg, { ...TINY, migrations, runningQueries, candidateQueries: "" });
    expect(made).toMatchObject({ refused: expect.stringContaining(word) });
  });
});

describe("what a model may send back", () => {
  const good = "ALTER TABLE t ADD COLUMN c text; UPDATE t SET c = a;";
  const trigger = `CREATE FUNCTION s() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN
    IF NEW.c IS NULL THEN NEW.c := NEW.a; ELSE NEW.a := NEW.c; END IF; RETURN NEW; END $$;
    CREATE TRIGGER s BEFORE INSERT ON t FOR EACH ROW EXECUTE FUNCTION s(); ALTER TABLE t ALTER COLUMN c SET NOT NULL;`;
  const clean = "DROP TRIGGER s ON t; DROP FUNCTION s(); ALTER TABLE t DROP COLUMN a;";

  it("accepts a correct one", async () => {
    expect(await failed(TINY, { expand: good + trigger, contract: clean })).toEqual([]);
  });
  it("refuses one where new rows miss the old column", async () => {
    expect(await failed(TINY, { expand: good, contract: "ALTER TABLE t DROP COLUMN a; ALTER TABLE t ALTER COLUMN c SET NOT NULL;" })).toContain("new");
  });
  it("refuses one where both names drift apart although every query passes", async () => {
    const b = { ...TINY, schema: TINY.schema.replace("a text NOT NULL", "a text") };
    const ids = await failed(b, { expand: good, contract: "ALTER TABLE t DROP COLUMN a;" });
    expect(ids).toEqual(["agree"]);
  });
  it("refuses one that forgets the backfill", async () => {
    const b = { ...TINY, schema: TINY.schema.replace("a text NOT NULL", "a text") };
    const ids = await failed(b, { expand: "ALTER TABLE t ADD COLUMN c text;" + trigger.replace("ALTER TABLE t ALTER COLUMN c SET NOT NULL;", ""), contract: clean });
    expect(ids).toEqual(["agree", "same"]);
  });
  it("refuses one that deletes the old column at once", async () => {
    expect(await failed(TINY, { expand: good + "ALTER TABLE t DROP COLUMN a;", contract: "" })).toEqual(expect.arrayContaining(["old", "kept"]));
  });
  it("refuses one that ends with other tables than the original", async () => {
    expect(await failed(TINY, { expand: good + trigger + "CREATE INDEX extra ON t (c);", contract: clean })).toEqual(["same"]);
  });
  it.each(["GRANT ALL ON t TO PUBLIC;", "CREATE ROLE x;", "ALTER TABLE t OWNER TO postgres;", "DELETE FROM t;", "ALTER TABLE t DISABLE TRIGGER ALL;",
    "CREATE FUNCTION z() RETURNS int LANGUAGE sql SECURITY DEFINER AS 'select 1'; DROP FUNCTION z();"])("refuses %s", async (extra) => {
    expect(await failed(TINY, { expand: good + trigger + extra, contract: clean })).toContain("kind");
  });
  it("refuses broken SQL and nonsense", async () => {
    expect(await failed(TINY, { expand: "ALTER TABL t;", contract: "" })).toContain("kind");
    expect(await failed(TINY, { expand: "ALTER TABLE nope ADD COLUMN x int;", contract: "" })).toContain("runs");
    expect((await failed(TINY, { expand: "", contract: "" })).length).toBeGreaterThan(0);
  });
});
