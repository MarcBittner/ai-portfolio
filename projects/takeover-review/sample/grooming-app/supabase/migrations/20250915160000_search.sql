create index customers_full_name on customers (salon_id, full_name);

create function search_customers(q text) returns setof customers
language sql stable security definer set search_path = public
as $$
  select * from customers where full_name ilike '%' || q || '%' or email ilike '%' || q || '%' order by full_name limit 20;
$$;
