-- CreateTable
CREATE TABLE "browsers" (
    "id" UUID NOT NULL,
    "last_seen" TIMESTAMPTZ(3) NOT NULL,

    CONSTRAINT "browsers_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "runs" (
    "id" UUID NOT NULL,
    "browser_id" UUID,
    "case_id" TEXT NOT NULL,
    "guards" JSONB NOT NULL,
    "answers" JSONB NOT NULL DEFAULT '[]',
    "created_at" TIMESTAMPTZ(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "runs_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "gifts" (
    "run_id" UUID NOT NULL,
    "id" TEXT NOT NULL,
    "form_key" TEXT,
    "cents" INTEGER NOT NULL,
    "student" TEXT NOT NULL,
    "born_on" TEXT NOT NULL,
    "time_zone" TEXT NOT NULL,
    "finished_on" TEXT,
    "account_status" TEXT,

    CONSTRAINT "gifts_pkey" PRIMARY KEY ("run_id","id")
);

-- CreateTable
CREATE TABLE "jobs" (
    "seq" SERIAL NOT NULL,
    "run_id" UUID NOT NULL,
    "gift_id" TEXT NOT NULL,
    "kind" TEXT NOT NULL,
    "state" TEXT NOT NULL DEFAULT 'todo',
    "reference" TEXT NOT NULL,
    "form_key" TEXT,
    "detail" TEXT,
    "their_id" TEXT,
    "due_at" TIMESTAMPTZ(3),
    "lease_until" TIMESTAMPTZ(3),
    "lease_by" TEXT,
    "version" INTEGER NOT NULL DEFAULT 0,
    "failures" INTEGER NOT NULL DEFAULT 0,
    "silent_checks" INTEGER NOT NULL DEFAULT 0,

    CONSTRAINT "jobs_pkey" PRIMARY KEY ("seq")
);

-- CreateTable
CREATE TABLE "entries" (
    "seq" SERIAL NOT NULL,
    "run_id" UUID NOT NULL,
    "movement" TEXT NOT NULL,
    "account" TEXT NOT NULL,
    "cents" INTEGER NOT NULL,
    "reference" TEXT NOT NULL,
    "reverses" TEXT,
    "memo" TEXT NOT NULL,
    "at" TIMESTAMPTZ(3) NOT NULL,

    CONSTRAINT "entries_pkey" PRIMARY KEY ("seq")
);

-- CreateTable
CREATE TABLE "messages" (
    "run_id" UUID NOT NULL,
    "event_id" TEXT NOT NULL,
    "type" TEXT NOT NULL,
    "at" TIMESTAMPTZ(3) NOT NULL,

    CONSTRAINT "messages_pkey" PRIMARY KEY ("run_id","event_id")
);

-- CreateTable
CREATE TABLE "questions" (
    "run_id" UUID NOT NULL,
    "key" TEXT NOT NULL,
    "job_seq" INTEGER NOT NULL,
    "who" TEXT NOT NULL,
    "title" TEXT NOT NULL,
    "facts" JSONB NOT NULL,
    "actions" JSONB NOT NULL,
    "answer" TEXT,
    "at" TIMESTAMPTZ(3) NOT NULL,

    CONSTRAINT "questions_pkey" PRIMARY KEY ("run_id","key")
);

-- CreateIndex
CREATE INDEX "browsers_last_seen_idx" ON "browsers"("last_seen");

-- CreateIndex
CREATE INDEX "runs_browser_id_idx" ON "runs"("browser_id");

-- CreateIndex
CREATE INDEX "runs_created_at_idx" ON "runs"("created_at");

-- CreateIndex
CREATE UNIQUE INDEX "gifts_run_id_form_key_key" ON "gifts"("run_id", "form_key");

-- CreateIndex
CREATE INDEX "jobs_run_id_reference_idx" ON "jobs"("run_id", "reference");

-- CreateIndex
CREATE UNIQUE INDEX "jobs_run_id_form_key_key" ON "jobs"("run_id", "form_key");

-- CreateIndex
CREATE INDEX "entries_run_id_idx" ON "entries"("run_id");

-- AddForeignKey
ALTER TABLE "runs" ADD CONSTRAINT "runs_browser_id_fkey" FOREIGN KEY ("browser_id") REFERENCES "browsers"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "gifts" ADD CONSTRAINT "gifts_run_id_fkey" FOREIGN KEY ("run_id") REFERENCES "runs"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "jobs" ADD CONSTRAINT "jobs_run_id_fkey" FOREIGN KEY ("run_id") REFERENCES "runs"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "entries" ADD CONSTRAINT "entries_run_id_fkey" FOREIGN KEY ("run_id") REFERENCES "runs"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "messages" ADD CONSTRAINT "messages_run_id_fkey" FOREIGN KEY ("run_id") REFERENCES "runs"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "questions" ADD CONSTRAINT "questions_run_id_fkey" FOREIGN KEY ("run_id") REFERENCES "runs"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- Records are only added. A correction is a new entry with a link to the old one.
CREATE FUNCTION refuse_entry_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION 'entries are never changed, post a correction instead';
END $$;
CREATE TRIGGER entries_never_change BEFORE UPDATE ON "entries" FOR EACH ROW EXECUTE FUNCTION refuse_entry_change();
