select o.id, o.stage, o.amount, h.changed_at
from {{ ref('stg_salesforce__opportunity') }} o
join {{ ref('stg_salesforce__opportunity_history') }} h on h.opportunity_id = o.id
