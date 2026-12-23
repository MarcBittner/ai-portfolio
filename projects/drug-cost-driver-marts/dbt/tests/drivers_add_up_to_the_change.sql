select sum(cost_q3 - cost_q2) as change, sum(price_effect + volume_effect + mix_effect) as parts
from {{ ref('mart_cost_drivers') }}
having abs(sum(cost_q3 - cost_q2) - sum(price_effect + volume_effect + mix_effect)) > 0.01
