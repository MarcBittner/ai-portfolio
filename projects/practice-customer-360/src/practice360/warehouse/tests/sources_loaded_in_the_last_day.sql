{{ config(severity='warn') }}
select source, loaded_at
from {{ source('raw', 'load_log') }}
where loaded_at < timestamp '2026-03-02 06:00:00' - interval 26 hour
