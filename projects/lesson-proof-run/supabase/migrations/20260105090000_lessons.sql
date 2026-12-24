create table public.child (
  id int primary key,
  grade int not null check (grade between 2 and 6),
  skill text not null,
  core text not null,
  theme text not null,
  time_zone text not null,
  starts time not null
);
comment on table public.child is 'Children are numbers. No name is stored, so no name can reach the writer.';

create table public.family_member (
  user_id uuid not null,
  child_id int not null references public.child on delete cascade,
  primary key (user_id, child_id)
);

create table public.lesson (
  id text primary key,
  child_id int not null references public.child on delete cascade,
  due_at timestamptz not null,
  status text not null default 'waiting'
    check (status in ('waiting', 'writing', 'proving', 'repairing', 'needs_person', 'published')),
  source text not null default 'draft' check (source in ('draft', 'reserve')),
  body text,
  text_hash text,
  -- why the lesson needs a person, or why the reserve lesson is in place
  note text,
  waits_for_person boolean not null default false,
  published_at timestamptz,
  check (status <> 'published' or body is not null)
);
create index lesson_child on public.lesson (child_id);
