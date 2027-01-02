UPDATE sync_state SET covered_until = greatest(covered_until, %s) WHERE client_id = %s;
