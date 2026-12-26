/** Writes one invented day of a Rails log for a small telehealth app: the same text a production server would write. */
interface Template { line: string; as: string; calls: number; fails?: number; sql: string[] }

const audit = `Audit Event Create|INSERT INTO "audit_events" ("actor_id", "action", "subject_id", "created_at") VALUES ($1, $2, $3, $4) RETURNING "id"`;
const get = (model: string, table: string, more = "") => `${model} Load|SELECT "${table}".* FROM "${table}"${more} WHERE "${table}"."id" = $1 LIMIT $2`;
const TEMPLATES: Template[] = [
  { line: `POST "/visits"`, as: "VisitsController#create", calls: 64, fails: 3, sql: [
    get("Patient", "patients"), get("Doctor", "doctors"), "BEGIN", get("Slot", "slots") + " FOR UPDATE",
    `Slot Update|UPDATE "slots" SET "taken" = $1, "updated_at" = $2 WHERE "slots"."id" = $3`,
    `Visit Create|INSERT INTO "visits" ("patient_id", "doctor_id", "slot_id", "state") VALUES ($1, $2, $3, $4) RETURNING "id"`,
    `Payment Create|INSERT INTO "payments" ("visit_id", "amount_cents", "state") VALUES ($1, $2, $3) RETURNING "id"`, audit, "COMMIT"] },
  { line: `PATCH "/visits/#/reschedule"`, as: "VisitsController#reschedule", calls: 17, fails: 1, sql: [
    "BEGIN", get("Visit", "visits") + " FOR UPDATE", `Slot Update|UPDATE "slots" SET "taken" = $1, "updated_at" = $2 WHERE "slots"."id" = $3`,
    `Visit Update|UPDATE "visits" SET "slot_id" = $1, "updated_at" = $2 WHERE "visits"."id" = $3`, audit, "COMMIT"] },
  { line: `POST "/visits/#/cancel"`, as: "VisitsController#cancel", calls: 11, sql: [
    "BEGIN", get("Visit", "visits") + " FOR UPDATE", `Visit Update|UPDATE "visits" SET "state" = $1, "updated_at" = $2 WHERE "visits"."id" = $3`,
    `Slot Update|UPDATE "slots" SET "taken" = $1, "updated_at" = $2 WHERE "slots"."id" = $3`,
    `Payment Update|UPDATE "payments" SET "refunded_cents" = $1, "state" = $2, "updated_at" = $3 WHERE "payments"."id" = $4`, audit, "COMMIT"] },
  { line: `POST "/payments/webhook"`, as: "PaymentsController#webhook", calls: 71, fails: 9, sql: [
    "BEGIN", `Payment Load|SELECT "payments".* FROM "payments" WHERE "payments"."provider_ref" = $1 LIMIT $2 FOR UPDATE`,
    `Payment Update|UPDATE "payments" SET "state" = $1, "updated_at" = $2 WHERE "payments"."id" = $3`,
    `Visit Update|UPDATE "visits" SET "state" = $1, "updated_at" = $2 WHERE "visits"."id" = $3`, audit, "COMMIT"] },
  { line: `POST "/letters"`, as: "LettersController#create", calls: 38, fails: 2, sql: [
    get("Patient", "patients"), get("Doctor", "doctors"), get("Visit", "visits"), "BEGIN",
    `Letter Create|INSERT INTO "letters" ("visit_id", "patient_id", "state") VALUES ($1, $2, $3) RETURNING "id"`,
    `Visit Update|UPDATE "visits" SET "letter_state" = $1, "updated_at" = $2 WHERE "visits"."id" = $3`, audit, "COMMIT"] },
  { line: `POST "/letters/#/revoke"`, as: "LettersController#revoke", calls: 4, sql: [
    "BEGIN", `Letter Update|UPDATE "letters" SET "state" = $1, "reason" = $2, "updated_at" = $3 WHERE "letters"."id" = $4`, audit, "COMMIT"] },
  { line: `GET "/letters/#"`, as: "LettersController#show", calls: 57, sql: [get("Letter", "letters"), get("Patient", "patients"), get("Doctor", "doctors")] },
  { line: `POST "/documents"`, as: "DocumentsController#create", calls: 33, fails: 4, sql: [
    "BEGIN", `Document Create|INSERT INTO "documents" ("patient_id", "kind", "s3_key") VALUES ($1, $2, $3) RETURNING "id"`,
    `Patient Update|UPDATE "patients" SET "documents_count" = COALESCE("documents_count", 0) + $1, "updated_at" = $2 WHERE "patients"."id" = $3`, audit, "COMMIT"] },
  { line: `GET "/documents/#"`, as: "DocumentsController#show", calls: 41, sql: [get("Document", "documents")] },
  { line: `PATCH "/patients/#"`, as: "PatientsController#update", calls: 22, fails: 1, sql: [
    "BEGIN", get("Patient", "patients"), `Patient Update|UPDATE "patients" SET "address" = $1, "phone" = $2, "updated_at" = $3 WHERE "patients"."id" = $4`, audit, "COMMIT"] },
  { line: `POST "/sign_in"`, as: "SessionsController#create", calls: 96, fails: 2, sql: [
    `Patient Load|SELECT "patients".* FROM "patients" WHERE "patients"."email" = $1 LIMIT $2`, "BEGIN",
    `Session Create|INSERT INTO "sessions" ("patient_id", "expires_at") VALUES ($1, $2) RETURNING "id"`,
    `Patient Update|UPDATE "patients" SET "last_seen_at" = $1, "updated_at" = $2 WHERE "patients"."id" = $3`, "COMMIT"] },
  { line: `DELETE "/sign_out"`, as: "SessionsController#destroy", calls: 19, sql: ["BEGIN", `Session Destroy|DELETE FROM "sessions" WHERE "sessions"."id" = $1`, "COMMIT"] },
  { line: `POST "/messages"`, as: "MessagesController#create", calls: 45, fails: 1, sql: [
    get("Patient", "patients"), "BEGIN", `Message Create|INSERT INTO "messages" ("patient_id", "body") VALUES ($1, $2) RETURNING "id"`, audit, "COMMIT"] },
  { line: `PATCH "/messages/#/read"`, as: "MessagesController#read", calls: 40, sql: [
    "BEGIN", `Message Update|UPDATE "messages" SET "read_at" = $1, "updated_at" = $2 WHERE "messages"."id" = $3`, "COMMIT"] },
  { line: "ReminderJob", as: "", calls: 24, fails: 2, sql: [
    `Visit Load|SELECT "visits".* FROM "visits" INNER JOIN "patients" ON "patients"."id" = "visits"."patient_id" WHERE "visits"."starts_at" < $1`,
    "BEGIN", `Message Create|INSERT INTO "messages" ("patient_id", "body") VALUES ($1, $2) RETURNING "id"`, "COMMIT"] },
  { line: `GET "/visits/#"`, as: "VisitsController#show", calls: 88, sql: [get("Visit", "visits"), get("Payment", "payments"), get("Doctor", "doctors")] },
  { line: `GET "/admin/day"`, as: "Admin::DaysController#show", calls: 12, sql: [
    `Visit Load|SELECT "visits".* FROM "visits" INNER JOIN "patients" ON "patients"."id" = "visits"."patient_id" ORDER BY "visits"."starts_at"`, get("Payment", "payments"), get("Letter", "letters")] },
  { line: `POST "/admin/articles"`, as: "Admin::ArticlesController#create", calls: 3, sql: [
    "BEGIN", `Article Create|INSERT INTO "articles" ("title", "body") VALUES ($1, $2) RETURNING "id"`, audit, "COMMIT"] },
  { line: `GET "/articles/#"`, as: "ArticlesController#show", calls: 74, sql: [get("Article", "articles")] },
];

/** Open tickets a week-old backlog would hold against each part of the app. */
export const TICKETS: Record<string, number> = {
  "POST /visits": 9, "PATCH /visits/:id/reschedule": 6, "POST /visits/:id/cancel": 4, "POST /payments/webhook": 7, "POST /letters": 8, "POST /letters/:id/revoke": 3,
  "GET /letters/:id": 1, "POST /documents": 6, "PATCH /patients/:id": 3, "POST /sign_in": 2, "POST /messages": 4, "ReminderJob": 2, "GET /visits/:id": 2, "POST /admin/articles": 1,
};
export const GUARDED = ["patients", "documents", "letters", "messages"];
export const PROPOSAL = ["POST /visits", "PATCH /visits/:id/reschedule", "POST /visits/:id/cancel"];

export function sampleLog(): string {
  let seed = 20261102;
  const random = () => { seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0; return seed / 4294967296; };
  const events: { at: number; text: string }[] = [];
  let id = 4000;
  for (const t of TEMPLATES) for (let i = 0; i < t.calls; i++) {
    const at = 7 * 3600 + random() * 13 * 3600, failed = i < (t.fails ?? 0);
    const tag = Math.floor(random() * 4294967296).toString(16).padStart(8, "0");
    const clock = new Date(Date.UTC(2026, 10, 2) + at * 1000).toISOString().slice(0, 19).replace("T", " ");
    const job = !t.as;
    const head = job ? `[ActiveJob] [${t.line}] [${tag}]` : `[${tag}]`;
    const lines = job ? [`Performing ${t.line} (Job ID: ${tag}) from Sidekiq(default)`]
      : [`Started ${t.line.replace("#", String(id++))} for 10.0.${Math.floor(random() * 9)}.${Math.floor(random() * 250)} at ${clock} +0000`, `Processing by ${t.as} as JSON`];
    for (const s of t.sql) {
      const ms = (0.2 + random() * 2).toFixed(1), last = s === "COMMIT" && failed;
      if (s.includes("|")) { const [name, sql] = s.split("|"); lines.push(`  ${name} (${ms}ms)  ${sql}`); } else lines.push(`  TRANSACTION (${ms}ms)  ${last ? "ROLLBACK" : s}`);
    }
    const ms = Math.floor(20 + random() * 180);
    if (job) lines.push(failed ? `Error performing ${t.line} (Job ID: ${tag}) from Sidekiq(default) in ${ms}ms: Net::ReadTimeout` : `Performed ${t.line} (Job ID: ${tag}) from Sidekiq(default) in ${ms}ms`);
    else lines.push(failed ? `Completed 500 Internal Server Error in ${ms}ms` : `Completed 200 OK in ${ms}ms`);
    lines.forEach((text, k) => events.push({ at: at + k * 0.004, text: `${head} ${text}` }));
  }
  return events.sort((a, b) => a.at - b.at).map((e) => e.text).join("\n") + "\n";
}
