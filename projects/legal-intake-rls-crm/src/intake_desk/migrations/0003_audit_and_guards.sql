-- Tamper-evident audit log: each row's hash covers the previous row's hash for the same firm.
create function app.audit_chain() returns trigger language plpgsql security definer
set search_path = pg_catalog, public as $$
declare p text;
begin
  perform pg_advisory_xact_lock(hashtextextended(new.firm_id::text, 0));
  select hash into p from audit_log where firm_id = new.firm_id order by id desc limit 1;
  new.prev_hash := coalesce(p, '');
  new.hash := encode(sha256(convert_to(
    new.prev_hash || '|' || new.firm_id::text || '|' || coalesce(new.actor::text, '') || '|' || new.action || '|' ||
    new.entity || '|' || new.entity_id || '|' || new.detail::text, 'UTF8')), 'hex');
  return new;
end $$;
create trigger audit_chain_ins before insert on audit_log for each row execute function app.audit_chain();

create function app.audit_immutable() returns trigger language plpgsql as $$
begin raise exception 'audit_log rows cannot be changed or deleted'; end $$;
create trigger audit_no_update before update or delete on audit_log for each row execute function app.audit_immutable();

-- Business rules the database enforces, so no client path can skip them.
-- Only an admin may clear a flagged conflict.
create function app.guard_conflict() returns trigger language plpgsql as $$
begin
  if old.conflict_status = 'flagged' and new.conflict_status = 'cleared'
     and new.firm_id not in (select app.my_admin_firms()) then
    raise exception 'only a firm admin can clear a conflict flag' using errcode = '42501';
  end if;
  return new;
end $$;
create trigger leads_guard_conflict before update on leads for each row execute function app.guard_conflict();

-- A draft cannot be approved while its lead has an open conflict flag.
create function app.guard_approval() returns trigger language plpgsql security definer
set search_path = pg_catalog, public as $$
begin
  if new.status = 'approved' and old.status <> 'approved'
     and exists (select 1 from leads where id = new.lead_id and conflict_status = 'flagged') then
    raise exception 'conflict check not cleared for this lead' using errcode = 'P0001';
  end if;
  return new;
end $$;
create trigger drafts_guard_approval before update on drafts for each row execute function app.guard_approval();
