-- CreateSchema
CREATE SCHEMA IF NOT EXISTS "public";

-- CreateEnum
CREATE TYPE "version_kind" AS ENUM ('seed', 'edit', 'landing', 'undo');

-- CreateEnum
CREATE TYPE "redline_status" AS ENUM ('pending', 'landed', 'dismissed');

-- CreateTable
CREATE TABLE "workspace" (
    "id" UUID NOT NULL,
    "created_at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "touched_at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "workspace_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "version" (
    "workspace_id" UUID NOT NULL,
    "number" INTEGER NOT NULL,
    "kind" "version_kind" NOT NULL,
    "author" TEXT NOT NULL,
    "note" TEXT NOT NULL,
    "clauses" JSONB NOT NULL,
    "redline_id" UUID,
    "created_at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "version_pkey" PRIMARY KEY ("workspace_id","number")
);

-- CreateTable
CREATE TABLE "redline" (
    "id" UUID NOT NULL,
    "workspace_id" UUID NOT NULL,
    "position" INTEGER NOT NULL,
    "title" TEXT NOT NULL,
    "instruction" TEXT NOT NULL,
    "drafted_by" TEXT NOT NULL,
    "drafted_on" INTEGER NOT NULL,
    "ops" JSONB NOT NULL,
    "own_words" BOOLEAN NOT NULL DEFAULT false,
    "status" "redline_status" NOT NULL DEFAULT 'pending',
    "landed_version" INTEGER,

    CONSTRAINT "redline_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "event" (
    "id" BIGSERIAL NOT NULL,
    "workspace_id" UUID NOT NULL,
    "at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "actor" TEXT NOT NULL,
    "text" TEXT NOT NULL,

    CONSTRAINT "event_pkey" PRIMARY KEY ("id")
);

-- CreateIndex
CREATE INDEX "workspace_touched_at_idx" ON "workspace"("touched_at");

-- CreateIndex
CREATE UNIQUE INDEX "redline_workspace_id_position_key" ON "redline"("workspace_id", "position");

-- CreateIndex
CREATE INDEX "event_workspace_id_id_idx" ON "event"("workspace_id", "id");

-- AddForeignKey
ALTER TABLE "version" ADD CONSTRAINT "version_workspace_id_fkey" FOREIGN KEY ("workspace_id") REFERENCES "workspace"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "redline" ADD CONSTRAINT "redline_workspace_id_fkey" FOREIGN KEY ("workspace_id") REFERENCES "workspace"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "event" ADD CONSTRAINT "event_workspace_id_fkey" FOREIGN KEY ("workspace_id") REFERENCES "workspace"("id") ON DELETE CASCADE ON UPDATE CASCADE;

