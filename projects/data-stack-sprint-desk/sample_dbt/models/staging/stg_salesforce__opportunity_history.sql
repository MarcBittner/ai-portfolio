select * from {{ source('salesforce', 'opportunity_history') }}
