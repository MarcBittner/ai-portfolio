select * from {{ source('netsuite', 'gl_account') }}
