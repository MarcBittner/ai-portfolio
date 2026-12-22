{% test matches_trail_length(model, column_name) %}
select e.event_id
from {{ model }} e
join {{ source('bronze', 'trails') }} t using (trail_id)
where abs(e.{{ column_name }} - t.distance_mi) > 0.05
{% endtest %}
