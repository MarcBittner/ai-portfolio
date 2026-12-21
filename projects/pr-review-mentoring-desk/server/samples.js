export const SAMPLES = [
  {
    id: 'session-reminders',
    title: 'Add session reminder endpoint',
    author: 'junior.dev',
    diff: `diff --git a/api/reminders.js b/api/reminders.js
--- a/api/reminders.js
+++ b/api/reminders.js
@@ -10,6 +10,24 @@ import { db } from './db.js';
 const router = express.Router();
+const SMS_API_KEY = "sk_live_51HxQ9exampleKEY";
+
+router.post('/reminders', (req, res) => {
+  const sql = "SELECT * FROM sessions WHERE client_id = '" + req.body.clientId + "'";
+  db.query(sql).then((rows) => {
+    console.log('sending reminder to', rows[0].patient_email);
+    sendSms(rows[0].phone, req.body.text, SMS_API_KEY);
+    res.json({ queued: rows.length });
+  });
+});
 export default router;
`,
  },
  {
    id: 'clean-change',
    title: 'Validate and test the reminder window',
    author: 'junior.dev',
    diff: `diff --git a/api/window.js b/api/window.js
--- a/api/window.js
+++ b/api/window.js
@@ -1,3 +1,10 @@
+export function reminderWindow(startIso, hours) {
+  const start = new Date(startIso);
+  if (Number.isNaN(start.getTime())) throw new RangeError('startIso is not a date');
+  return new Date(start.getTime() - hours * 3600_000).toISOString();
+}
diff --git a/tests/window.test.js b/tests/window.test.js
--- a/tests/window.test.js
+++ b/tests/window.test.js
@@ -0,0 +1,5 @@
+import test from 'node:test';
+import assert from 'node:assert';
+import { reminderWindow } from '../api/window.js';
+test('24h before', () => assert.equal(reminderWindow('2026-01-02T10:00:00Z', 24), '2026-01-01T10:00:00.000Z'));
`,
  },
];

export const DOC_TEMPLATE = {
  title: 'Queue session reminders instead of sending inline',
  context: 'Reminders are sent inside the HTTP request, so a slow SMS vendor makes the booking call slow and a vendor outage loses reminders.',
  decision: 'The API stores a reminder row and a worker sends it; the endpoint returns 202 with the reminder id.',
  alternatives: 'Keep inline sending with a timeout; use a managed queue service.',
  consequences: 'Bookings stay fast during vendor outages. We now operate a worker and must monitor queue age.',
};
