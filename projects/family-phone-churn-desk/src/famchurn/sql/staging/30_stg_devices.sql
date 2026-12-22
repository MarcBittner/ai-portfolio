create table stg_devices as
select serial, lower(trim(email)) as family, activated_on
from raw_product_devices;
