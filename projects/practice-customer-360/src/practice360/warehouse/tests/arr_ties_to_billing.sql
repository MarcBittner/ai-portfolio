select billing_arr, practice_arr, billing_arr - practice_arr as gap
from {{ ref('arr_tieout') }}
where billing_arr <> practice_arr
