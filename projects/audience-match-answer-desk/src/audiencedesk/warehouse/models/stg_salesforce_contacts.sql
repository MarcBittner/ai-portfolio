SELECT sf_id, first_name, last_name,
       lower(trim(email)) AS email,
       right(regexp_replace(phone, '[^0-9]', '', 'g'), 10) AS phone,
       loyalty_tier, loaded_at
FROM {{ source('raw', 'salesforce_contacts') }}
QUALIFY row_number() OVER (PARTITION BY sf_id ORDER BY loaded_at DESC) = 1
