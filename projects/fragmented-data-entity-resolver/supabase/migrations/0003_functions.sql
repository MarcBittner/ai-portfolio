create function rs_state(p_dataset text) returns jsonb
language sql stable security invoker set search_path = public as $$
  select jsonb_build_object(
    'decisions', coalesce((select jsonb_agg(jsonb_build_object('a', a, 'b', b, 'verdict', verdict)) from decisions where visitor = auth.uid() and dataset = p_dataset), '[]'::jsonb),
    'proposals', coalesce((select jsonb_agg(jsonb_build_object('a', a, 'b', b, 'proposal', proposal)) from proposals where visitor = auth.uid() and dataset = p_dataset), '[]'::jsonb),
    'audit', coalesce((select jsonb_agg(entry order by id) from audit where visitor = auth.uid() and dataset = p_dataset), '[]'::jsonb)
  )
$$;

create function rs_propose(p_dataset text, p_a text, p_b text, p_proposal jsonb) returns void
language sql volatile security invoker set search_path = public as $$
  insert into proposals (dataset, a, b, proposal) values (p_dataset, p_a, p_b, p_proposal)
  on conflict (visitor, dataset, a, b) do update set proposal = excluded.proposal
$$;

create function rs_decide(p_dataset text, p_a text, p_b text, p_verdict text, p_entry jsonb) returns void
language plpgsql volatile security invoker set search_path = public as $$
begin
  if (select count(*) from audit where visitor = auth.uid() and dataset = p_dataset) >= 500 then
    raise exception 'the audit log is full, reset to continue';
  end if;
  insert into decisions (dataset, a, b, verdict) values (p_dataset, p_a, p_b, p_verdict)
  on conflict (visitor, dataset, a, b) do update set verdict = excluded.verdict;
  insert into audit (dataset, entry) values (p_dataset, p_entry);
end $$;

create function rs_reset(p_dataset text) returns void
language plpgsql volatile security invoker set search_path = public as $$
begin
  delete from decisions where visitor = auth.uid() and dataset = p_dataset;
  delete from proposals where visitor = auth.uid() and dataset = p_dataset;
  delete from audit where visitor = auth.uid() and dataset = p_dataset;
end $$;

do $$
declare f record;
begin
  for f in select p.oid::regprocedure as sig from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'public' and p.proname like 'rs\_%' loop
    execute format('revoke all on function %s from public, anon', f.sig);
    execute format('grant execute on function %s to authenticated, service_role', f.sig);
  end loop;
end $$;
