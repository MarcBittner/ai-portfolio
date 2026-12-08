-- Each probe runs as one user under the `authenticated` role, so row-level security applies.
-- Outcome: rows:N for a statement that ran, err:<sqlstate> for one that was refused.
create function pg_temp.as_user(u uuid, q text) returns text language plpgsql as $$
declare n int; res text;
begin
  perform set_config('request.jwt.claim.sub', u::text, true);
  set local role authenticated;
  begin
    execute q;
    get diagnostics n = row_count;
    raise exception using errcode = 'XXRB0', message = 'rows:' || n;
  exception
    when sqlstate 'XXRB0' then res := sqlerrm;
    when others then res := 'err:' || sqlstate;
  end;
  reset role;
  return res;
end $$;

create temp table probes(name text, who uuid, q text, expect text);
insert into probes values
 ('Harbor chair reads a Harbor meeting', '00000000-0000-0000-0000-00000000a001',
  $q$select 1 from meetings where id='00000000-0000-0000-0000-0000000e0001'$q$, 'rows:1'),
 ('Harbor chair reads a Riverside meeting by guessed id', '00000000-0000-0000-0000-00000000a001',
  $q$select 1 from meetings where id='00000000-0000-0000-0000-0000000e0003'$q$, 'rows:0'),
 ('Riverside chair reads a Harbor meeting by guessed id', '00000000-0000-0000-0000-00000000b001',
  $q$select 1 from meetings where id='00000000-0000-0000-0000-0000000e0001'$q$, 'rows:0'),
 ('Riverside chair reads Harbor transcript lines', '00000000-0000-0000-0000-00000000b001',
  $q$select 1 from lines where meeting_id='00000000-0000-0000-0000-0000000e0001'$q$, 'rows:0'),
 ('Riverside secretary accepts a Harbor action item', '00000000-0000-0000-0000-00000000b002',
  $q$update items set state='accepted' where id='00000000-0000-0000-0000-0000000f0002'$q$, 'rows:0'),
 ('Harbor secretary inserts a meeting stamped with Riverside org id', '00000000-0000-0000-0000-00000000a002',
  $q$insert into meetings(org_id,title,held_on) values('00000000-0000-0000-0000-0000000000b0','x','2026-12-01')$q$, 'err:42501'),
 ('Harbor member updates an item they do not own', '00000000-0000-0000-0000-00000000a003',
  $q$update items set done=true where id='00000000-0000-0000-0000-0000000f0002'$q$, 'rows:0'),
 ('Observer accepts an item', '00000000-0000-0000-0000-00000000a004',
  $q$update items set state='accepted' where id='00000000-0000-0000-0000-0000000f0002'$q$, 'rows:0'),
 ('Secretary accepts an item', '00000000-0000-0000-0000-00000000a002',
  $q$update items set state='accepted' where id='00000000-0000-0000-0000-0000000f0002'$q$, 'rows:1'),
 ('Member marks their own item done', '00000000-0000-0000-0000-00000000a003',
  $q$update items set done=true where id='00000000-0000-0000-0000-0000000f0001'$q$, 'rows:1'),
 ('Member changes the state of their own item', '00000000-0000-0000-0000-00000000a003',
  $q$update items set state='rejected' where id='00000000-0000-0000-0000-0000000f0001'$q$, 'err:42501'),
 ('Secretary changes sharing', '00000000-0000-0000-0000-00000000a002',
  $q$update meetings set shared=false where id='00000000-0000-0000-0000-0000000e0001'$q$, 'err:42501'),
 ('Member reads the audit log', '00000000-0000-0000-0000-00000000a003',
  $q$select 1 from audit_log$q$, 'rows:0'),
 ('Funder reads the shared meeting', '00000000-0000-0000-0000-00000000c001',
  $q$select 1 from meetings where id='00000000-0000-0000-0000-0000000e0001'$q$, 'rows:1'),
 ('Funder reads the confidential meeting', '00000000-0000-0000-0000-00000000c001',
  $q$select 1 from meetings where id='00000000-0000-0000-0000-0000000e0002'$q$, 'rows:0'),
 ('Funder reads the other organisation meeting', '00000000-0000-0000-0000-00000000c001',
  $q$select 1 from meetings where id='00000000-0000-0000-0000-0000000e0003'$q$, 'rows:0'),
 ('Funder accepts an item on a shared meeting', '00000000-0000-0000-0000-00000000c001',
  $q$update items set state='accepted' where id='00000000-0000-0000-0000-0000000f0002'$q$, 'rows:0'),
 ('Chair reads the audit log', '00000000-0000-0000-0000-00000000a001',
  $q$select 1 from audit_log$q$, 'rows:3');

create temp table results as
  select name, expect, pg_temp.as_user(who, q) as actual from probes;
select name, expect, actual, actual = expect as pass from results order by name;

select app.verify_chain('00000000-0000-0000-0000-0000000000a0') as chain_ok_before;
update audit_log set detail = 'edited' where seq = 2;
select app.verify_chain('00000000-0000-0000-0000-0000000000a0') as chain_ok_after_edit;

do $$
declare bad int;
begin
  select count(*) into bad from results where actual <> expect;
  if bad > 0 then raise exception '% probe(s) failed', bad; end if;
  if not exists (select 1) or app.verify_chain('00000000-0000-0000-0000-0000000000a0') then
    raise exception 'edited audit entry was not detected';
  end if;
end $$;
