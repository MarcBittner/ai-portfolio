select * from {{ ref('mart_completion') }} where completed > students
