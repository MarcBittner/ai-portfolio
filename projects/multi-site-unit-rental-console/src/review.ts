export interface Finding {
  rule: string;
  file: string;
  line: number;
  severity: "block" | "warn";
  message: string;
}

const SQL_WORD = /\b(SELECT|INSERT|UPDATE|DELETE)\b/i;
const LOOP_OPEN = /\b(for|while)\b\s*\(|\.(map|forEach)\(|for\s+\w+\s+of\b/;
const QUERY_CALL = /\.(prepare|get|all|run|query)\(/;

export function reviewPatch(patch: string): Finding[] {
  const out: Finding[] = [];
  let file = "";
  let newLine = 0;
  let loopLine = -99;
  const touched = new Set<string>();
  let addedLines = 0;
  for (const raw of patch.split("\n")) {
    if (raw.startsWith("+++ b/")) { file = raw.slice(6).trim(); touched.add(file); continue; }
    if (raw.startsWith("--- ")) continue;
    const hunk = /^@@ -\d+(?:,\d+)? \+(\d+)/.exec(raw);
    if (hunk) { newLine = Number(hunk[1]) - 1; loopLine = -99; continue; }
    if (raw.startsWith("-")) continue;
    newLine++;
    const added = raw.startsWith("+");
    const text = raw.slice(1);
    if (LOOP_OPEN.test(text)) loopLine = newLine;
    if (!added) continue;
    addedLines++;
    if (SQL_WORD.test(text) && (/\$\{/.test(text) || /["'`]\s*\+/.test(text) || /\+\s*["'`]/.test(text))) {
      out.push({ rule: "sql-concat", file, line: newLine, severity: "block", message: "SQL built from a string. Use ? placeholders so the value cannot change the query." });
    }
    if (QUERY_CALL.test(text) && newLine - loopLine <= 4 && loopLine > 0 && loopLine !== newLine) {
      out.push({ rule: "query-in-loop", file, line: newLine, severity: "block", message: "A query runs once per row of the loop above. Fetch the whole set in one query (join or IN) or index it." });
    }
    if (/SELECT\s+\*/i.test(text)) {
      out.push({ rule: "select-star", file, line: newLine, severity: "warn", message: "List the columns. SELECT * breaks callers when a column is added." });
    }
    if (/console\.log\(/.test(text)) {
      out.push({ rule: "debug-log", file, line: newLine, severity: "warn", message: "Remove the debug log or route it through the request logger." });
    }
  }
  const src = [...touched].some((f) => f.startsWith("src/"));
  const tests = [...touched].some((f) => f.startsWith("test/"));
  if (src && !tests) {
    out.push({ rule: "no-test", file: "(whole patch)", line: 0, severity: "block", message: "Source changed but no test file did. Add the test that fails without this change." });
  }
  if (addedLines > 400) {
    out.push({ rule: "too-big", file: "(whole patch)", line: 0, severity: "warn", message: `${addedLines} added lines is hard to review well. Split it so each piece fits one sitting.` });
  }
  return out;
}

export const SAMPLES: Record<string, { title: string; patch: string }> = {
  hotfix: {
    title: "Hotfix as first written: quick, and it works on the test site",
    patch: `--- a/src/incident.ts
+++ b/src/incident.ts
@@ -40,6 +40,14 @@ export function delinquent(db: Db, facility: number) {
+  const leases = db.prepare("SELECT * FROM leases WHERE facility_id = " + facility).all();
+  for (const l of leases) {
+    const row = db.prepare("SELECT MAX(paid_on) AS last FROM payments WHERE lease_id = " + l.id).get();
+    console.log("checking", l.id);
+    if (daysLate(row.last) > 30) out.push(l);
+  }
`,
  },
  fixed: {
    title: "The patch after review: one query, an index, and a test",
    patch: `--- a/src/incident.ts
+++ b/src/incident.ts
@@ -40,6 +40,10 @@ export function delinquent(db: Db, facility: number) {
+  const rows = db.prepare(JOINED).all(facility);
+  for (const l of rows) {
+    if (daysLate(l.last, l.start_date) > GRACE_DAYS) out.push(l);
+  }
--- a/src/db.ts
+++ b/src/db.ts
@@ -20,0 +21,1 @@
+export const FIX_INDEX = "CREATE INDEX idx_payments_lease ON payments(lease_id, paid_on)";
--- a/test/incident.test.ts
+++ b/test/incident.test.ts
@@ -1,0 +2,4 @@
+test("joined and per-lease reports agree", () => {
+  assert.deepEqual(joined.rows, perLease.rows);
+});
`,
  },
};
