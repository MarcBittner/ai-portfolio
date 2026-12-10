CREATE TABLE "BidLine" (
  "code" TEXT PRIMARY KEY,
  "description" TEXT NOT NULL,
  "unit" TEXT NOT NULL,
  "bidQty" DOUBLE PRECISION NOT NULL,
  "unitCents" INTEGER NOT NULL,
  "installedQty" DOUBLE PRECISION NOT NULL
);

CREATE TABLE "ChangeOrder" (
  "id" SERIAL PRIMARY KEY,
  "code" TEXT NOT NULL REFERENCES "BidLine"("code") ON DELETE CASCADE ON UPDATE CASCADE,
  "quantity" DOUBLE PRECISION NOT NULL,
  "note" TEXT NOT NULL,
  "readBy" TEXT NOT NULL,
  "status" TEXT NOT NULL DEFAULT 'pending',
  "reason" TEXT,
  "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
  "decidedAt" TIMESTAMP(3)
);

CREATE INDEX "ChangeOrder_code_idx" ON "ChangeOrder"("code");
