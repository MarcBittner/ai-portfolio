-- product: every phone belongs to a family billing knows
select d.serial from stg_devices d anti join stg_subscriptions s using (family)
