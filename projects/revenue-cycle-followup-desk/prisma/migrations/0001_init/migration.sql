-- CreateSchema
CREATE SCHEMA IF NOT EXISTS "public";

-- CreateTable
CREATE TABLE "Batch" (
    "id" SERIAL NOT NULL,
    "feed" TEXT NOT NULL,
    "asOf" TIMESTAMP(3) NOT NULL,
    "receivedAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "accepted" BOOLEAN NOT NULL,
    "rowCount" INTEGER NOT NULL,
    "controlTotalCents" INTEGER NOT NULL,
    "problems" JSONB NOT NULL,

    CONSTRAINT "Batch_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "Claim" (
    "claimNo" TEXT NOT NULL,
    "facility" TEXT NOT NULL,
    "payer" TEXT NOT NULL,
    "serviceDate" TIMESTAMP(3) NOT NULL,
    "filingDeadline" TIMESTAMP(3) NOT NULL,
    "billedCents" INTEGER NOT NULL,
    "expectedCents" INTEGER NOT NULL,
    "owner" TEXT,
    "followUp" TEXT NOT NULL DEFAULT 'none',
    "writeoffRequester" TEXT,
    "batchId" INTEGER NOT NULL,

    CONSTRAINT "Claim_pkey" PRIMARY KEY ("claimNo")
);

-- CreateTable
CREATE TABLE "Remit" (
    "remitNo" TEXT NOT NULL,
    "claimNo" TEXT NOT NULL,
    "paidCents" INTEGER NOT NULL,
    "reasonCode" TEXT,
    "postedOn" TIMESTAMP(3) NOT NULL,
    "batchId" INTEGER NOT NULL,

    CONSTRAINT "Remit_pkey" PRIMARY KEY ("remitNo")
);

-- CreateTable
CREATE TABLE "BillingRequest" (
    "id" SERIAL NOT NULL,
    "claimNo" TEXT NOT NULL,
    "note" TEXT NOT NULL,
    "requestedBy" TEXT NOT NULL,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "BillingRequest_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "AuditEvent" (
    "seq" INTEGER NOT NULL,
    "at" TEXT NOT NULL,
    "actor" TEXT NOT NULL,
    "role" TEXT NOT NULL,
    "action" TEXT NOT NULL,
    "claimNo" TEXT,
    "detail" TEXT NOT NULL,
    "prevHash" TEXT NOT NULL,
    "hash" TEXT NOT NULL,

    CONSTRAINT "AuditEvent_pkey" PRIMARY KEY ("seq")
);

-- CreateTable
CREATE TABLE "Certification" (
    "id" SERIAL NOT NULL,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "certifiedBy" TEXT NOT NULL,
    "claimsAsOf" TIMESTAMP(3) NOT NULL,
    "remitsAsOf" TIMESTAMP(3) NOT NULL,
    "claimCount" INTEGER NOT NULL,
    "billedCents" INTEGER NOT NULL,
    "paidCents" INTEGER NOT NULL,
    "openCents" INTEGER NOT NULL,
    "rows" TEXT NOT NULL,
    "sha256" TEXT NOT NULL,

    CONSTRAINT "Certification_pkey" PRIMARY KEY ("id")
);

-- CreateIndex
CREATE INDEX "Remit_claimNo_idx" ON "Remit"("claimNo");

-- AddForeignKey
ALTER TABLE "Remit" ADD CONSTRAINT "Remit_claimNo_fkey" FOREIGN KEY ("claimNo") REFERENCES "Claim"("claimNo") ON DELETE RESTRICT ON UPDATE CASCADE;


CREATE FUNCTION audit_is_append_only() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION 'audit history is append-only';
END $$;

CREATE TRIGGER audit_no_change BEFORE UPDATE OR DELETE ON "AuditEvent"
  FOR EACH ROW EXECUTE FUNCTION audit_is_append_only();
