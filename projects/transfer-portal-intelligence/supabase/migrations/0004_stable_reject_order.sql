create or replace function tpi_reject_reasons(p_day int) returns jsonb
language sql stable security invoker set search_path = public as $$
  select coalesce(jsonb_agg(to_jsonb(t)), '[]'::jsonb) from (
    select reject_reason as reason, count(*)::int as n from source_records where not accepted and run_day <= p_day group by 1 order by n desc, reason
  ) t
$$;
revoke all on function tpi_reject_reasons(int) from public, anon;
grant execute on function tpi_reject_reasons(int) to authenticated, service_role;
