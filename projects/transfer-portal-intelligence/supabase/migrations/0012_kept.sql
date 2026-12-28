-- Checked answers of the model, kept so that a restart does not ask again. Only the server reads or writes them.
create table kept (key text primary key check (length(key) < 1200), data jsonb not null, made timestamptz not null default now());
alter table kept enable row level security;
revoke all on kept from anon, authenticated;
grant all on kept to service_role;
