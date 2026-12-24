create table invoices (
  id uuid primary key default gen_random_uuid(),
  salon_id uuid not null references salons (id) on delete cascade,
  customer_id uuid not null references customers (id),
  number text not null,
  status text not null default 'open' check (status in ('open', 'paid', 'void')),
  issued_on date not null default current_date,
  unique (salon_id, number)
);

create table invoice_lines (
  id uuid primary key default gen_random_uuid(),
  invoice_id uuid not null references invoices (id) on delete cascade,
  description text not null,
  amount_cents integer not null check (amount_cents <> 0)
);

create table payments (
  id uuid primary key default gen_random_uuid(),
  invoice_id uuid not null references invoices (id) on delete cascade,
  amount_cents integer not null check (amount_cents > 0),
  method text not null check (method in ('card', 'cash', 'transfer')),
  paid_at timestamptz not null default now()
);

alter table invoices enable row level security;
alter table invoice_lines enable row level security;
alter table payments enable row level security;

create policy "invoices_member" on invoices for all to authenticated using (is_salon_member(salon_id));
create policy "invoice_lines_member" on invoice_lines for all to authenticated
  using (exists (select 1 from invoices i where i.id = invoice_lines.invoice_id and is_salon_member(i.salon_id)));
create policy "payments_member" on payments for all to authenticated
  using (exists (select 1 from invoices i where i.id = payments.invoice_id and is_salon_member(i.salon_id)));

create view invoice_totals with (security_invoker = true) as
  select i.id as invoice_id, i.salon_id, i.number, coalesce(sum(l.amount_cents), 0) as total_cents
  from invoices i left join invoice_lines l on l.invoice_id = i.id
  group by i.id;
