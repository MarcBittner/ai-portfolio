-- crm: families billing lost are marked churned
select e.family from fct_subscription_ends e join stg_families f using (family)
where e.outcome = 'churned' and f.crm_churned_on is null
