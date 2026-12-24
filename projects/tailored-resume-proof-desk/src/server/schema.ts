import { sql } from 'drizzle-orm'
import { boolean, check, foreignKey, index, integer, pgTable, primaryKey, text, timestamp, uuid } from 'drizzle-orm/pg-core'
import type { LineKind, Origin } from '../core/types.ts'

const at = (name: string) => timestamp(name, { withTimezone: true, mode: 'date' })

export const workspace = pgTable('workspace', {
  id: uuid('id').primaryKey(),
  seenAt: at('seen_at').notNull().defaultNow(),
}, (t) => [index('workspace_seen_at').on(t.seenAt)])

export const resumeLine = pgTable('resume_line', {
  id: integer('id').primaryKey().generatedAlwaysAsIdentity(),
  workspaceId: uuid('workspace_id').notNull().references(() => workspace.id, { onDelete: 'cascade' }),
  position: integer('position').notNull(),
  kind: text('kind').$type<LineKind>().notNull(),
  job: text('job'),
  rev: integer('rev').notNull().default(1),
}, (t) => [
  index('resume_line_workspace').on(t.workspaceId, t.position),
  check('resume_line_kind', sql`${t.kind} in ('summary', 'role', 'bullet', 'skills', 'education')`),
])

/** Every wording a resume line has had. The current one is the row at `resume_line.rev`. */
export const resumeRevision = pgTable('resume_revision', {
  lineId: integer('line_id').notNull().references(() => resumeLine.id, { onDelete: 'cascade' }),
  rev: integer('rev').notNull(),
  text: text('text').notNull(),
}, (t) => [primaryKey({ columns: [t.lineId, t.rev] })])

export const application = pgTable('application', {
  id: integer('id').primaryKey().generatedAlwaysAsIdentity(),
  workspaceId: uuid('workspace_id').notNull().references(() => workspace.id, { onDelete: 'cascade' }),
  title: text('title').notNull(),
  employer: text('employer').notNull(),
  posting: text('posting').notNull(),
  sentAt: at('sent_at'),
}, (t) => [index('application_workspace').on(t.workspaceId)])

/** A tailored line always names the resume line, and the revision of it, that it rests on. */
export const tailoredLine = pgTable('tailored_line', {
  id: integer('id').primaryKey().generatedAlwaysAsIdentity(),
  applicationId: integer('application_id').notNull().references(() => application.id, { onDelete: 'cascade' }),
  resumeLineId: integer('resume_line_id').notNull(),
  resumeRev: integer('resume_rev').notNull(),
  text: text('text').notNull(),
  origin: text('origin').$type<Origin>().notNull(),
  leftOut: boolean('left_out').notNull().default(false),
  version: integer('version').notNull().default(1),
}, (t) => [
  index('tailored_line_application').on(t.applicationId),
  index('tailored_line_evidence').on(t.resumeLineId, t.resumeRev),
  foreignKey({ columns: [t.resumeLineId, t.resumeRev], foreignColumns: [resumeRevision.lineId, resumeRevision.rev], name: 'tailored_line_evidence_fk' }).onDelete('cascade'),
  check('tailored_line_origin', sql`${t.origin} in ('resume', 'app', 'you')`),
])
