select campaign_id, client_name, service_line, market
from {{ ref('brz_crm_accounts') }}
