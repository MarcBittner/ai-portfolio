import type { Inputs } from "./review";

export const SAMPLE: Inputs = {
  sql: `-- Made-up prototype: a lesson planner for teachers
create table lesson_plans (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null,
  title text not null,
  body text
);
alter table lesson_plans enable row level security;
create policy own_plans on lesson_plans for all to authenticated
  using (owner_id = (select auth.uid()));

create table teacher_profiles (
  id uuid primary key,
  full_name text,
  email text,
  school text
);
alter table teacher_profiles enable row level security;
create policy read_profiles on teacher_profiles for select to authenticated
  using (true);

create table workshop_signups (
  id bigint generated always as identity primary key,
  email text not null,
  notes text
);

create view signup_list as select email, notes from workshop_signups;

insert into storage.buckets (id, name, public) values ('class-uploads', 'class-uploads', true);
`,
  env: `NEXT_PUBLIC_SUPABASE_URL=https://example.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=replace-me
NEXT_PUBLIC_SUPABASE_SERVICE_ROLE_KEY=replace-me
RESEND_API_KEY=replace-me
`,
  vercel: `{
  "headers": [
    { "source": "/api/(.*)", "headers": [{ "key": "Access-Control-Allow-Origin", "value": "*" }] }
  ]
}
`,
};

export const REPAIRED: Inputs = {
  sql: SAMPLE.sql
    .replace("for select to authenticated\n  using (true);", "for select to authenticated\n  using (id = (select auth.uid()));")
    .replace("create view signup_list as", "create view signup_list with (security_invoker = true) as")
    .replace("'class-uploads', true", "'class-uploads', false") +
    `
alter table workshop_signups enable row level security;
create table audit_log (id bigint generated always as identity primary key, at timestamptz default now(), action text);
alter table audit_log enable row level security;
`,
  env: SAMPLE.env.replace("NEXT_PUBLIC_SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_SERVICE_ROLE_KEY"),
  vercel: `{
  "headers": [
    { "source": "/(.*)", "headers": [
      { "key": "Content-Security-Policy", "value": "default-src 'self'; frame-ancestors 'none'" },
      { "key": "X-Content-Type-Options", "value": "nosniff" },
      { "key": "Referrer-Policy", "value": "strict-origin-when-cross-origin" }
    ] },
    { "source": "/api/(.*)", "headers": [{ "key": "Access-Control-Allow-Origin", "value": "https://app.example.org" }] }
  ]
}
`,
};
