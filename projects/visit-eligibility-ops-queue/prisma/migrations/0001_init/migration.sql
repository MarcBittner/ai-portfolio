CREATE TABLE "Check" (
    "id" SERIAL PRIMARY KEY,
    "batch" TEXT NOT NULL,
    "visitRef" TEXT NOT NULL,
    "patient" TEXT NOT NULL,
    "payer" TEXT NOT NULL,
    "visitAt" TIMESTAMP(3) NOT NULL,
    "status" TEXT NOT NULL DEFAULT 'QUEUED',
    "attempts" INTEGER NOT NULL DEFAULT 0,
    "round" INTEGER NOT NULL DEFAULT 1,
    "runAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "leaseUntil" TIMESTAMP(3),
    "worker" TEXT,
    "reasons" TEXT[] DEFAULT ARRAY[]::TEXT[],
    "response" JSONB,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE "Event" (
    "id" SERIAL PRIMARY KEY,
    "checkId" INTEGER NOT NULL REFERENCES "Check"("id") ON DELETE CASCADE ON UPDATE CASCADE,
    "at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "actor" TEXT NOT NULL,
    "detail" TEXT NOT NULL
);

CREATE UNIQUE INDEX "Check_batch_visitRef_key" ON "Check"("batch", "visitRef");
CREATE INDEX "Check_status_runAt_idx" ON "Check"("status", "runAt");
CREATE INDEX "Event_checkId_idx" ON "Event"("checkId");
