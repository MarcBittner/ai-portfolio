select coverage_check, count(*) as claims, round(sum(billed_amount), 2) as billed, round(sum(paid_amount), 2) as paid
from {{ ref('claims_enriched') }}
group by coverage_check
