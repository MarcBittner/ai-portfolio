-- Product dashboard: phones with no answered check-in all month / phones with check-ins that month.
select count(*) filter (where answered = 0) as lost, count(*) as base
from raw_product_checkins
where month = $month
