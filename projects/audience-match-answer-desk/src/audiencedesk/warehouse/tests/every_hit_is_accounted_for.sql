-- Each distinct hit received is either loaded or set aside with a reason.
SELECT hit_id FROM {{ source('raw', 'adobe_hits') }}
EXCEPT SELECT hit_id FROM {{ ref('stg_adobe_hits') }}
EXCEPT SELECT hit_id FROM {{ ref('rejected_adobe_hits') }}
