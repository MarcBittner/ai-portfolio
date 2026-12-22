select store_code, name, region, effective_from as valid_from,
       coalesce(lead(effective_from) over (partition by store_code order by effective_from),
                '9999-12-31') as valid_to
from stores
