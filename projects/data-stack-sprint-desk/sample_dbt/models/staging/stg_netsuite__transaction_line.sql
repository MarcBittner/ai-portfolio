select * from {{ source('netsuite', 'transaction_line') }}
