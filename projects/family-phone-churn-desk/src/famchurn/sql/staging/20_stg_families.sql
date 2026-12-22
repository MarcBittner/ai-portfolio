-- CRM holds one person several times; the earliest contact wins, any churn mark is kept.
create table stg_families as
select lower(trim(email)) as family,
       arg_min(channel, contact_id) as channel,
       min(created_on) as signed_up_on,
       max(churned_on) as crm_churned_on,
       count(*) as crm_records
from raw_crm_contacts
group by 1;
