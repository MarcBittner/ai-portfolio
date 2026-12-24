create table if not exists rooms (
  id text primary key,
  last_seen timestamptz not null default now()
);
create table if not exists plans (
  id bigint generated always as identity primary key,
  room text not null references rooms on delete cascade,
  name text not null,
  about text not null,
  revision int not null default 0
);
create index if not exists plans_room on plans (room);
create table if not exists answers (
  plan bigint not null references plans on delete cascade,
  question text not null,
  value text not null,
  revision int not null,
  changed_by text not null,
  changed_at timestamptz not null default now(),
  primary key (plan, question)
);
create table if not exists signoffs (
  plan bigint not null references plans on delete cascade,
  section text not null,
  revision int not null,
  signed_by text not null,
  signed_at timestamptz not null default now(),
  basis jsonb not null,
  primary key (plan, section)
);
create table if not exists events (
  plan bigint not null references plans on delete cascade,
  revision int not null,
  kind text not null check (kind in ('ANSWER', 'SIGN_OFF', 'PACKAGE')),
  subject text not null,
  was text not null default '',
  now text not null default '',
  withdrew text[] not null default '{}',
  by_role text not null,
  at timestamptz not null default now(),
  primary key (plan, revision)
);
create table if not exists packages (
  plan bigint not null references plans on delete cascade,
  number int not null,
  revision int not null,
  sent_by text not null,
  sent_at timestamptz not null default now(),
  answers jsonb not null,
  signoffs jsonb not null,
  primary key (plan, number)
);
