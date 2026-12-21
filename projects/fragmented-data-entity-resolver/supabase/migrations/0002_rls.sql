revoke all on all tables in schema public from anon, authenticated;
revoke all on all sequences in schema public from anon, authenticated;
grant usage on schema public to authenticated, service_role;
grant all on all tables in schema public to service_role;
grant all on all sequences in schema public to service_role;

do $$
declare t text;
begin
  foreach t in array array['records','truth_key','visitors','decisions','proposals','audit'] loop
    execute format('alter table %I enable row level security', t);
  end loop;
  execute 'grant select on records to authenticated';
  execute 'create policy records_read on records for select to authenticated using (true)';
  foreach t in array array['decisions','proposals','audit'] loop
    execute format('grant select, insert, update, delete on %I to authenticated', t);
    execute format('create policy %I on %I for all to authenticated using (visitor = auth.uid()) with check (visitor = auth.uid())', t || '_own', t);
  end loop;
end $$;

grant select, insert, update, delete on visitors to authenticated;
create policy visitors_own on visitors for all to authenticated using (id = auth.uid()) with check (id = auth.uid());
grant usage, select on sequence audit_id_seq to authenticated;
