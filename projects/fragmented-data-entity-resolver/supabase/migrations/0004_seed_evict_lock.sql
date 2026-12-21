-- Additive: the previous app keeps working against this schema.

create function rs_seed(p_dataset text, p_records jsonb, p_truth jsonb) returns void
language plpgsql volatile security definer set search_path = public as $$
begin
  perform pg_advisory_xact_lock(hashtext('rs_seed'));
  if (select count(*) from records where dataset = p_dataset) = jsonb_array_length(p_records)
     and (select count(*) from truth_key where dataset = p_dataset) = jsonb_array_length(p_truth) then
    return;
  end if;
  delete from truth_key where dataset = p_dataset;
  delete from records where dataset = p_dataset;
  insert into records (dataset, ord, id, source, raw)
    select p_dataset, (r.ord - 1)::int, r.rec ->> 'id', r.rec ->> 'source', r.rec
    from jsonb_array_elements(p_records) with ordinality as r(rec, ord);
  insert into truth_key (dataset, id, entity, trap)
    select p_dataset, t ->> 'id', t ->> 'entity', coalesce(t ->> 'trap', '')
    from jsonb_array_elements(p_truth) as t;
end $$;

create function rs_evict(p_ttl_ms bigint) returns void
language plpgsql volatile security definer set search_path = public, auth as $$
begin
  delete from auth.users where id in (
    select id from visitors where seen_at < (extract(epoch from now()) * 1000)::bigint - p_ttl_ms
  );
  delete from auth.users u
  where u.is_anonymous and u.created_at < now() - interval '15 minutes'
    and not exists (select 1 from visitors v where v.id = u.id);
end $$;

-- The audit cap (500) lives here only; test/memory-store.ts mirrors it.
create or replace function rs_decide(p_dataset text, p_a text, p_b text, p_verdict text, p_entry jsonb) returns void
language plpgsql volatile security invoker set search_path = public as $$
begin
  perform 1 from visitors where id = auth.uid() for update;
  if (select count(*) from audit where visitor = auth.uid() and dataset = p_dataset) >= 500 then
    raise exception 'the audit log is full, reset to continue';
  end if;
  insert into decisions (dataset, a, b, verdict) values (p_dataset, p_a, p_b, p_verdict)
  on conflict (visitor, dataset, a, b) do update set verdict = excluded.verdict;
  insert into audit (dataset, entry) values (p_dataset, p_entry);
end $$;

revoke all on function rs_seed(text, jsonb, jsonb), rs_evict(bigint) from public, anon, authenticated;
grant execute on function rs_seed(text, jsonb, jsonb), rs_evict(bigint) to service_role;
