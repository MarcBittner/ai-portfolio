do $$ begin
  create role app_user nologin;
exception when duplicate_object or unique_violation then null;
end $$;

grant usage on schema app, auth to app_user;
grant execute on function auth.uid() to app_user;

-- security definer: policies ask these without recursing into the policies of the tables they read.
create function app.has_role(brand uuid, wanted text) returns boolean
language sql stable security definer set search_path = app, pg_temp as
$$ select exists (select 1 from app.memberships m where m.user_id = auth.uid() and m.brand_id = brand and m.role = wanted) $$;

create function app.is_member(brand uuid) returns boolean
language sql stable security definer set search_path = app, pg_temp as
$$ select exists (select 1 from app.memberships m where m.user_id = auth.uid() and m.brand_id = brand) $$;

create function app.delivered_to_me(doc uuid) returns boolean
language sql stable security definer set search_path = app, pg_temp as
$$ select exists (select 1 from app.deliveries d join app.documents x on x.id = d.document_id
     where d.document_id = doc and d.candidate_id = auth.uid() and x.status = 'published') $$;

create function app.doc_brand(doc uuid) returns uuid
language sql stable security definer set search_path = app, pg_temp as
$$ select brand_id from app.documents where id = doc $$;

create function app.item_brand(item uuid) returns uuid
language sql stable security definer set search_path = app, pg_temp as
$$ select d.brand_id from app.items i join app.documents d on d.id = i.document_id where i.id = item $$;

create function app.my_state() returns text
language sql stable security definer set search_path = app, pg_temp as
$$ select state from app.users where id = auth.uid() $$;

alter table app.brands enable row level security;
alter table app.users enable row level security;
alter table app.memberships enable row level security;
alter table app.documents enable row level security;
alter table app.items enable row level security;
alter table app.notes enable row level security;
alter table app.addenda enable row level security;
alter table app.deliveries enable row level security;
alter table app.events enable row level security;

grant select on app.brands, app.users, app.memberships, app.documents, app.items, app.notes, app.addenda, app.deliveries, app.events to app_user;
grant update (status, published_at) on app.documents to app_user;
grant update (body, status) on app.items to app_user;
grant insert on app.notes, app.deliveries, app.events to app_user;
grant update (received_at) on app.deliveries to app_user;

create policy brands_read on app.brands for select to app_user
  using (app.is_member(id) or exists (select 1 from app.documents d where d.brand_id = brands.id and app.delivered_to_me(d.id)));

create policy users_read on app.users for select to app_user
  using (id = auth.uid() or exists (select 1 from app.memberships m where m.user_id = users.id and app.is_member(m.brand_id))
    or exists (select 1 from app.deliveries d where d.candidate_id = users.id and app.is_member(app.doc_brand(d.document_id))));

create policy memberships_read on app.memberships for select to app_user using (app.is_member(brand_id));

create policy documents_read on app.documents for select to app_user
  using (app.is_member(brand_id) or app.delivered_to_me(id));
create policy documents_publish on app.documents for update to app_user
  using (app.has_role(brand_id, 'counsel')) with check (app.has_role(brand_id, 'counsel'));

create policy items_read on app.items for select to app_user
  using (app.is_member(app.doc_brand(document_id)) or app.delivered_to_me(document_id));
create policy items_change on app.items for update to app_user
  using (app.is_member(app.doc_brand(document_id))) with check (app.is_member(app.doc_brand(document_id)));

create policy notes_read on app.notes for select to app_user
  using (app.has_role(app.item_brand(item_id), 'counsel')
    or (audience = 'brand_and_counsel' and app.has_role(app.item_brand(item_id), 'owner')));
create policy notes_write on app.notes for insert to app_user
  with check (author_id = auth.uid() and (app.has_role(app.item_brand(item_id), 'counsel')
    or (audience = 'brand_and_counsel' and app.has_role(app.item_brand(item_id), 'owner'))));

create policy addenda_read on app.addenda for select to app_user
  using (app.is_member(app.doc_brand(document_id)) or (state = app.my_state() and app.delivered_to_me(document_id)));

create policy deliveries_read on app.deliveries for select to app_user
  using (candidate_id = auth.uid() or app.is_member(app.doc_brand(document_id)));
create policy deliveries_send on app.deliveries for insert to app_user
  with check (app.has_role(app.doc_brand(document_id), 'owner'));
create policy deliveries_receipt on app.deliveries for update to app_user
  using (candidate_id = auth.uid()) with check (candidate_id = auth.uid());

create policy events_read on app.events for select to app_user using (app.is_member(brand_id));
create policy events_write on app.events for insert to app_user with check (actor_id = auth.uid() and app.is_member(brand_id));

create function app.guard_item() returns trigger language plpgsql set search_path = app, pg_temp as $$
declare brand uuid := app.doc_brand(old.document_id);
begin
  if (select status from app.documents where id = old.document_id) = 'published' then
    raise exception 'This document is published. Its text is locked.';
  end if;
  if new.body is distinct from old.body then
    new.status := 'drafted';
  elsif new.status is distinct from old.status then
    if new.status in ('approved', 'changes_requested') then
      if not app.has_role(brand, 'counsel') then raise exception 'Only counsel can approve or return an item.'; end if;
      if old.status <> 'in_review' then raise exception 'Only an item in review can be decided.'; end if;
    elsif new.status = 'in_review' then
      if old.status = 'approved' then raise exception 'This item is already approved.'; end if;
      if length(trim(new.body)) = 0 then raise exception 'An empty item cannot go to review.'; end if;
    end if;
  end if;
  return new;
end $$;
create trigger guard_item before update on app.items for each row execute function app.guard_item();

create function app.guard_publish() returns trigger language plpgsql set search_path = app, pg_temp as $$
begin
  if old.status = 'published' then raise exception 'A published document cannot be changed.'; end if;
  if new.status = 'published' then
    if exists (select 1 from app.items where document_id = new.id and status <> 'approved') then
      raise exception 'Every item needs counsel approval before publishing.';
    end if;
    new.published_at := now();
  end if;
  return new;
end $$;
create trigger guard_publish before update on app.documents for each row execute function app.guard_publish();

create function app.guard_delivery() returns trigger language plpgsql set search_path = app, pg_temp as $$
begin
  if tg_op = 'INSERT' then
    if (select status from app.documents where id = new.document_id) <> 'published' then
      raise exception 'Only a published document can be sent to a candidate.';
    end if;
    new.delivered_at := now(); new.received_at := null;
  else
    if old.received_at is not null then raise exception 'Receipt is already recorded.'; end if;
    new.received_at := now();
  end if;
  return new;
end $$;
create trigger guard_delivery before insert or update on app.deliveries for each row execute function app.guard_delivery();

-- The only write a user with no membership yet may make: create a brand and become its owner.
create function app.sign_up_brand(brand_name text, owner_name text, fee int, royalty numeric, invest_low int, invest_high int)
returns uuid language plpgsql security definer set search_path = app, pg_temp as $$
declare u uuid; b uuid; d uuid; c uuid;
begin
  if length(trim(owner_name)) < 2 then raise exception 'Enter your name.'; end if;
  if fee < 0 or royalty < 0 or royalty > 50 or invest_low < 0 or invest_high < invest_low then
    raise exception 'Check the figures: royalty 0 to 50, high estimate not below low.';
  end if;
  insert into app.brands (name) values (trim(brand_name)) returning id into b;
  insert into app.users (name, kind) values (trim(owner_name), 'brand') returning id into u;
  insert into app.memberships values (u, b, 'owner');
  select id into c from app.users where kind = 'counsel' order by name limit 1;
  insert into app.memberships values (c, b, 'counsel');
  insert into app.documents (brand_id, title) values (b, '2027 franchise disclosure document') returning id into d;
  insert into app.items (document_id, number, title, body) values
    (d, 5, 'Initial fees', format('The initial franchise fee is $%s, paid when you sign the franchise agreement. It is not refundable.', to_char(fee, 'FM999,999,999'))),
    (d, 6, 'Other fees', format('You pay a royalty of %s%% of gross sales, weekly.', royalty)),
    (d, 7, 'Estimated initial investment', format('Your total estimated initial investment is $%s to $%s.', to_char(invest_low, 'FM999,999,999'), to_char(invest_high, 'FM999,999,999'))),
    (d, 19, 'Financial performance representations', 'We do not make any representations about a franchisee''s future financial performance.');
  insert into app.events (brand_id, actor_id, name) values (b, u, 'signed_up'), (b, u, 'first_draft_ready');
  return u;
end $$;
revoke execute on function app.sign_up_brand(text, text, int, numeric, int, int) from public;
grant execute on function app.sign_up_brand(text, text, int, numeric, int, int) to app_user;
