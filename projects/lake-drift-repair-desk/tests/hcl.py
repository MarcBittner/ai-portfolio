from lakedesk.sample import COLUMN

TERRAFORM = '''resource "aws_glue_catalog_table" "{name}" {{
  name          = "{name}"
  database_name = var.lake_database
  table_type    = "EXTERNAL_TABLE"

  parameters = {{
    classification  = "parquet"
    row_key         = "{key}"
    freshness_hours = "{fresh}"
  }}

  storage_descriptor {{
    location = "s3://${{var.lake_bucket}}/{name}/"

{columns}
  }}

  partition_keys {{
    name = "run"
    type = "string"
  }}
}}
'''
BEDS_TF = TERRAFORM.format(name="beds", key="site", fresh=8,
                           columns="\n".join(COLUMN.format(n, t) for n, t in [("site", "string"), ("open", "int")]))
