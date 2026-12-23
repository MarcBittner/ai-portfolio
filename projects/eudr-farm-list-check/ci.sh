# The plain postgres image has no PostGIS.
ci_service postgres postgis/postgis:16-3.4
ci_python
