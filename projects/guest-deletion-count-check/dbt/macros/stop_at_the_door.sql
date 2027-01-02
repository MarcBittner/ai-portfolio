{#- Run before every nightly load. A line that matches a finished request is removed before anything copies it.
    The list holds keyed hashes only. A purchase made after the day of the request is a new one and passes. -#}
{% macro stop_at_the_door() %}
delete from landing.ticket_shop_file as f
where exists (
  select 1 from privacy.deletion_list as d
  where f.bought_at < d.requested_on + interval 1 day
    and d.key_hash in (
      sha256('{{ var("list_key") }}|guest|' || f.guest_no),
      sha256('{{ var("list_key") }}|email|' || lower(trim(f.email))),
      sha256('{{ var("list_key") }}|phone|' || f.phone),
      sha256('{{ var("list_key") }}|person|' || lower(f.name) || '|' || lower(trim(f.email)))
    )
)
{% endmacro %}
