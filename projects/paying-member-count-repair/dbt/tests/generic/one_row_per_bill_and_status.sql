{% test one_row_per_bill_and_status(model) %}
select bill_id, status from {{ model }} group by bill_id, status having count(*) > 1
{% endtest %}
