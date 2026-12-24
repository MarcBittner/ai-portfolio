select * from {{ source('salesforce', 'opportunity') }}
