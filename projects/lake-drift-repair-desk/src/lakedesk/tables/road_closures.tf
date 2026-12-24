resource "aws_glue_catalog_table" "road_closures" {
  name          = "road_closures"
  database_name = var.lake_database
  table_type    = "EXTERNAL_TABLE"

  parameters = {
    classification  = "parquet"
    row_key         = "road_id"
    freshness_hours = "6"
  }

  storage_descriptor {
    location = "s3://${var.lake_bucket}/road_closures/"

    columns {
      name = "road_id"
      type = "string"
    }
    columns {
      name = "county"
      type = "string"
    }
    columns {
      name = "closed"
      type = "boolean"
    }
  }

  partition_keys {
    name = "run"
    type = "string"
  }
}
