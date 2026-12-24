alter table public.child enable row level security;
alter table public.family_member enable row level security;
alter table public.lesson enable row level security;
alter table public.proof enable row level security;

revoke all on public.child, public.family_member, public.lesson, public.proof from anon, authenticated;
grant usage on schema public to authenticated;
grant select on public.family_member to authenticated;
-- A family reads the lesson, not the run behind it.
grant select (id, child_id, due_at, status, body, published_at) on public.lesson to authenticated;

create policy "a user sees their own family rows" on public.family_member
  for select to authenticated using (user_id = (select auth.uid()));

create policy "a family reads the published lessons of its own child" on public.lesson
  for select to authenticated using (
    status = 'published'
    and child_id in (select f.child_id from public.family_member f where f.user_id = (select auth.uid()))
  );
