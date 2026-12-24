-- The part to copy. It needs one table "lesson" with the columns body, text_hash and status.
-- The database works out the hash itself, so the application cannot name a proof for a text that it did not prove.

create table public.proof (
  id bigint generated always as identity primary key,
  text_hash text not null,
  verdict text not null check (verdict in ('passed', 'failed', 'needs_person')),
  engine text not null,
  lines int not null check (lines > 0),
  wrong int not null,
  not_checked int not null,
  words int not null default 0,
  report jsonb not null,
  micros bigint not null default 0,
  created_at timestamptz not null default now(),
  check (verdict <> 'passed' or (wrong = 0 and not_checked = 0))
);
create index proof_text on public.proof (text_hash, id desc);

create function public.hash_lesson_text() returns trigger language plpgsql set search_path = '' as $$
begin
  new.text_hash := case when new.body is null then null
    else encode(sha256(convert_to(new.body, 'UTF8')), 'hex') end;
  return new;
end $$;

create trigger lesson_text_hash before insert or update on public.lesson
  for each row execute function public.hash_lesson_text();

create function public.require_proof() returns trigger language plpgsql security definer set search_path = '' as $$
declare
  latest text;
begin
  if new.status <> 'published' then return null; end if;
  -- the newest proof counts: a later, stricter check can take an older pass back
  select p.verdict into latest from public.proof p where p.text_hash = new.text_hash order by p.id desc limit 1;
  if latest = 'passed' then return null; end if;
  if latest is null then
    raise exception 'lesson % cannot be published: no proof exists for this text (hash %)', new.id, left(new.text_hash, 12)
      using errcode = 'check_violation', hint = 'Prove the lesson again. A proof belongs to one exact text.';
  end if;
  raise exception 'lesson % cannot be published: its proof says %', new.id, latest
    using errcode = 'check_violation', hint = 'Repair the wrong lines, then prove the whole lesson again.';
end $$;

create constraint trigger published_needs_proof after insert or update on public.lesson
  deferrable initially immediate
  for each row execute function public.require_proof();

create function public.proof_is_final() returns trigger language plpgsql set search_path = '' as $$
begin
  raise exception 'a proof is written once and never changed' using errcode = 'check_violation';
end $$;

create trigger proof_final before update or delete on public.proof
  for each row execute function public.proof_is_final();
