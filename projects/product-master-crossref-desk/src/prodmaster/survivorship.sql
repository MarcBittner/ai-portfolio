-- One winning value per golden item and field: most trusted feed, then the fuller value.
SELECT golden_id, field, value, feed, source_sku,
       count(DISTINCT lower(value)) OVER (PARTITION BY golden_id, field) AS distinct_values
FROM attribute_values
QUALIFY row_number() OVER (PARTITION BY golden_id, field ORDER BY priority, length(value) DESC, source_sku) = 1
ORDER BY golden_id, field
