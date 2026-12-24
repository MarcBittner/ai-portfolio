create table salons (
  id uuid primary key default gen_random_uuid(),
  name text not null
);

create table members (
  salon_id uuid not null references salons (id),
  user_id uuid not null references auth.users (id),
  primary key (salon_id, user_id)
);

create table customers (
  id uuid primary key default gen_random_uuid(),
  salon_id uuid not null references salons (id),
  full_name text not null
);

create schema private;

-- Calls itself three times for every step, so 25 steps would take days.
create function private.voucher_is_valid(step integer) returns boolean
language plpgsql immutable
as $$
begin
  return step = 0 or (private.voucher_is_valid(step - 1) and private.voucher_is_valid(step - 1) and private.voucher_is_valid(step - 1));
end;
$$;

create table vouchers (
  id uuid primary key default gen_random_uuid(),
  salon_id uuid not null references salons (id),
  code text not null check (private.voucher_is_valid(25 + char_length(code) % 5))
);

alter table salons enable row level security;
alter table members enable row level security;
alter table vouchers enable row level security;

create policy "members_self" on members for select to authenticated using (user_id = auth.uid());
create policy "salons_member" on salons for all to authenticated
  using (id in (select salon_id from members where user_id = auth.uid()));
create policy "vouchers_member" on vouchers for all to authenticated
  using (salon_id in (select salon_id from members where user_id = auth.uid()));
