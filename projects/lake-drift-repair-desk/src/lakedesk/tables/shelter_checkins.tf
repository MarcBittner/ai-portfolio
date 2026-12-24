resource "aws_glue_catalog_table" "shelter_checkins" {
  name          = "shelter_checkins"
  database_name = var.lake_database
  table_type    = "EXTERNAL_TABLE"

  parameters = {
    classification  = "parquet"
    row_key         = "shelter_id"
    freshness_hours = "8"
  }

  storage_descriptor {
    location = "s3://${var.lake_bucket}/shelter_checkins/"

    columns {
      name = "shelter_id"
      type = "string"
    }
    columns {
      name = "county"
      type = "string"
    }
    columns {
      name = "people"
      type = "int"
    }
  }

  partition_keys {
    name = "run"
    type = "string"
  }
}
