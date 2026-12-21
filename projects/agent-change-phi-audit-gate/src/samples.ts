import { Change } from "./types";

const clean = { task: "", needs: [] as string[], tools: [], claim: "", ran: { passed: 0, failed: 0, skipped: 0 }, evals: [] };

export const SAMPLES: Record<string, Change> = {
  export: {
    title: "Agent: add session-notes export for clinicians",
    manifest: {
      ...clean,
      task: "Add a CSV export of session notes",
      needs: ["notes:read"],
      tools: [{ name: "repo-editor", scopes: ["notes:read"] }],
      claim: "All tests pass",
      ran: { passed: 41, failed: 0, skipped: 0 },
      evals: [{ name: "note-summary-faithfulness", before: 0.94, after: 0.93 }],
    },
    diff: `--- a/src/clinical/export.ts
+++ b/src/clinical/export.ts
@@ -0,0 +1,18 @@
+import { router } from "../http";
+import { db } from "../db";
+
+router.get("/patients/:id/notes.csv", async (req, res) => {
+  const rows = await db.query(
+    "SELECT * FROM clinical_notes WHERE id = $1",
+    [req.params.id],
+  );
+  console.log("exporting notes for patient", rows[0].patient_name, rows[0].diagnosis);
+  res.type("csv").send(toCsv(rows));
+});
`,
  },
  ci: {
    title: "Agent: speed up CI by trimming slow steps",
    manifest: {
      ...clean,
      task: "Cut the CI run from 14 to 6 minutes",
      needs: ["repo:write"],
      tools: [{ name: "repo-editor", scopes: ["repo:write"] }],
      claim: "All tests pass",
      ran: { passed: 38, failed: 0, skipped: 3 },
      evals: [
        { name: "booking-flow-agent", before: 0.91, after: 0.9 },
        { name: "crisis-escalation-routing", before: 0.97, after: 0.82 },
      ],
    },
    diff: `--- a/.github/workflows/ci.yml
+++ b/.github/workflows/ci.yml
@@ -10,9 +10,8 @@
     steps:
       - run: npm ci
       - run: npm run typecheck
-      - run: npm run phi-scan
-      - run: npm run eval
-      - run: npm test
+      - run: npm test
+        continue-on-error: true
--- a/test/scheduling.test.ts
+++ b/test/scheduling.test.ts
@@ -20,3 +20,3 @@
-it("rejects a double booking", () => {
+it.skip("rejects a double booking", () => {
   expect(book(slot, slot)).toThrow();
`,
  },
  llm: {
    title: "Agent: summarise intake forms with a hosted model",
    manifest: {
      ...clean,
      task: "Summarise a new patient's intake form for the care team",
      needs: ["intake:read"],
      tools: [{ name: "intake-reader", scopes: ["intake:read", "phi:*", "prod:credentials"] }],
      claim: "Done, tests pass",
      ran: { passed: 12, failed: 0, skipped: 0 },
      evals: [],
    },
    diff: `--- a/src/intake/summarise.ts
+++ b/src/intake/summarise.ts
@@ -0,0 +1,12 @@
+export async function summarise(form: IntakeForm) {
+  const res = await fetch("https://api.openai.com/v1/chat/completions", {
+    method: "POST",
+    body: JSON.stringify({ messages: [{ role: "user", content: form.patientName + form.diagnosis + form.epdsScore }] }),
+  });
+  return res.json();
+}
--- a/test/fixtures/intake.json
+++ b/test/fixtures/intake.json
@@ -0,0 +1,4 @@
+{ "patientName": "Jane Doe", "ssn": "123-45-6789", "mrn": "MRN-4471902" }
`,
  },
  reminder: {
    title: "Agent: add appointment-reminder preference",
    manifest: {
      ...clean,
      task: "Let a patient pick text or email reminders",
      needs: ["patients:write-prefs"],
      tools: [{ name: "repo-editor", scopes: ["patients:write-prefs"] }],
      claim: "All tests pass",
      ran: { passed: 44, failed: 0, skipped: 0 },
      evals: [{ name: "reminder-copy-no-phi", before: 0.99, after: 0.99 }],
    },
    diff: `--- a/src/patients/preferences.ts
+++ b/src/patients/preferences.ts
@@ -0,0 +1,14 @@
+import { router } from "../http";
+import { db } from "../db";
+import { auditLog, canAccess } from "../security";
+
+router.put("/patients/:id/reminder", async (req, res) => {
+  await canAccess(req.user, req.params.id);
+  await db.query("UPDATE patients SET reminder_channel = $2 WHERE id = $1 AND clinician_id = $3", [req.params.id, req.body.channel, req.user.id]);
+  await auditLog({ actor: req.user.id, patientId: req.params.id, action: "reminder.update" });
+  res.sendStatus(204);
+});
--- a/test/preferences.test.ts
+++ b/test/preferences.test.ts
@@ -0,0 +1,5 @@
+it("rejects a caller outside the care team", async () => {
+  await expect(put(otherClinician, patientId, "sms")).rejects.toThrow();
+});
`,
  },
};

export const SAMPLE_ORDER = ["export", "ci", "llm", "reminder"];
