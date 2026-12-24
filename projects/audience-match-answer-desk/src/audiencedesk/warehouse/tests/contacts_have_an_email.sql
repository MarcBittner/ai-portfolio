SELECT * FROM {{ ref('source_records') }} WHERE source <> 'Adobe' AND coalesce(email, '') = ''
