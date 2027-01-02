select loan_id, county from {{ ref('property') }} where is_main
