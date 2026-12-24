CREATE TABLE "application" (
	"id" integer PRIMARY KEY GENERATED ALWAYS AS IDENTITY (sequence name "application_id_seq" INCREMENT BY 1 MINVALUE 1 MAXVALUE 2147483647 START WITH 1 CACHE 1),
	"workspace_id" uuid NOT NULL,
	"title" text NOT NULL,
	"employer" text NOT NULL,
	"posting" text NOT NULL,
	"sent_at" timestamp with time zone
);
--> statement-breakpoint
CREATE TABLE "resume_line" (
	"id" integer PRIMARY KEY GENERATED ALWAYS AS IDENTITY (sequence name "resume_line_id_seq" INCREMENT BY 1 MINVALUE 1 MAXVALUE 2147483647 START WITH 1 CACHE 1),
	"workspace_id" uuid NOT NULL,
	"position" integer NOT NULL,
	"kind" text NOT NULL,
	"job" text,
	"rev" integer DEFAULT 1 NOT NULL,
	CONSTRAINT "resume_line_kind" CHECK ("resume_line"."kind" in ('summary', 'role', 'bullet', 'skills', 'education'))
);
--> statement-breakpoint
CREATE TABLE "resume_revision" (
	"line_id" integer NOT NULL,
	"rev" integer NOT NULL,
	"text" text NOT NULL,
	CONSTRAINT "resume_revision_line_id_rev_pk" PRIMARY KEY("line_id","rev")
);
--> statement-breakpoint
CREATE TABLE "tailored_line" (
	"id" integer PRIMARY KEY GENERATED ALWAYS AS IDENTITY (sequence name "tailored_line_id_seq" INCREMENT BY 1 MINVALUE 1 MAXVALUE 2147483647 START WITH 1 CACHE 1),
	"application_id" integer NOT NULL,
	"resume_line_id" integer NOT NULL,
	"resume_rev" integer NOT NULL,
	"text" text NOT NULL,
	"origin" text NOT NULL,
	"left_out" boolean DEFAULT false NOT NULL,
	"version" integer DEFAULT 1 NOT NULL,
	CONSTRAINT "tailored_line_origin" CHECK ("tailored_line"."origin" in ('resume', 'app', 'you'))
);
--> statement-breakpoint
CREATE TABLE "workspace" (
	"id" uuid PRIMARY KEY NOT NULL,
	"seen_at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
ALTER TABLE "application" ADD CONSTRAINT "application_workspace_id_workspace_id_fk" FOREIGN KEY ("workspace_id") REFERENCES "public"."workspace"("id") ON DELETE cascade ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "resume_line" ADD CONSTRAINT "resume_line_workspace_id_workspace_id_fk" FOREIGN KEY ("workspace_id") REFERENCES "public"."workspace"("id") ON DELETE cascade ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "resume_revision" ADD CONSTRAINT "resume_revision_line_id_resume_line_id_fk" FOREIGN KEY ("line_id") REFERENCES "public"."resume_line"("id") ON DELETE cascade ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "tailored_line" ADD CONSTRAINT "tailored_line_application_id_application_id_fk" FOREIGN KEY ("application_id") REFERENCES "public"."application"("id") ON DELETE cascade ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "tailored_line" ADD CONSTRAINT "tailored_line_evidence_fk" FOREIGN KEY ("resume_line_id","resume_rev") REFERENCES "public"."resume_revision"("line_id","rev") ON DELETE cascade ON UPDATE no action;--> statement-breakpoint
CREATE INDEX "application_workspace" ON "application" USING btree ("workspace_id");--> statement-breakpoint
CREATE INDEX "resume_line_workspace" ON "resume_line" USING btree ("workspace_id","position");--> statement-breakpoint
CREATE INDEX "tailored_line_application" ON "tailored_line" USING btree ("application_id");--> statement-breakpoint
CREATE INDEX "tailored_line_evidence" ON "tailored_line" USING btree ("resume_line_id","resume_rev");--> statement-breakpoint
CREATE INDEX "workspace_seen_at" ON "workspace" USING btree ("seen_at");