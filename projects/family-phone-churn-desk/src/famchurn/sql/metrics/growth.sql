-- Growth dashboard: CRM records marked churned / CRM records not yet churned on the 1st.
select count(*) filter (where date_trunc('month', churned_on) = $month) as lost,
       count(*) filter (where created_on < $month and (churned_on is null or churned_on >= $month)) as base
from raw_crm_contacts
