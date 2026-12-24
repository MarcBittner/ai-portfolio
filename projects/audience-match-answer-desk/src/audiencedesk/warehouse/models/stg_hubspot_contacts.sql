SELECT hs_id, first_name, last_name,
       lower(trim(email)) AS email,
       right(regexp_replace(phone, '[^0-9]', '', 'g'), 10) AS phone,
       sf_contact_id, email_opt_in, loaded_at
FROM {{ source('raw', 'hubspot_contacts') }}
QUALIFY row_number() OVER (PARTITION BY hs_id ORDER BY loaded_at DESC) = 1
