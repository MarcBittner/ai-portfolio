select measure, person_id from {{ ref('fct_measure_member') }} group by 1, 2 having count(*) > 1
