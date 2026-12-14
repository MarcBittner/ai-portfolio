export const SCHEMA = `
create table transcripts (
  id text primary key,
  case_name text not null,
  witness text not null,
  read_deadline date not null,
  certified_at timestamptz
);
create table lines (
  transcript_id text not null references transcripts(id),
  page int not null,
  line int not null,
  speaker text not null,
  body text not null,
  primary key (transcript_id, page, line)
);
create type erratum_kind as enum ('typo', 'substantive');
create type erratum_status as enum ('pending', 'accepted', 'rejected');
create table errata (
  id serial primary key,
  transcript_id text not null,
  page int not null,
  line int not null,
  original text not null,
  replacement text not null,
  kind erratum_kind not null,
  reason text,
  status erratum_status not null default 'pending',
  created_at timestamptz not null default now(),
  decided_at timestamptz,
  foreign key (transcript_id, page, line) references lines(transcript_id, page, line),
  check (replacement <> original),
  check (kind = 'typo' or length(trim(coalesce(reason, ''))) >= 10)
);
create unique index one_pending_per_line on errata (transcript_id, page, line) where status = 'pending';
create table audit (
  id serial primary key,
  transcript_id text not null,
  at timestamptz not null default now(),
  event text not null,
  detail text not null
);
create function block_after_certify() returns trigger as $$
begin
  if exists (select 1 from transcripts where id = new.transcript_id and certified_at is not null) then
    raise exception 'transcript is certified' using errcode = 'P0001';
  end if;
  return new;
end $$ language plpgsql;
create trigger errata_locked before insert on errata for each row execute function block_after_certify();
`;
