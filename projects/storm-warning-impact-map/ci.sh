# The API tests need PostGIS, which the plain postgres image does not carry.
ci_service postgres postgis/postgis:16-3.4
ci_default
