select * from {{ ref('readings') }} where used and status = 'entered-in-error'
