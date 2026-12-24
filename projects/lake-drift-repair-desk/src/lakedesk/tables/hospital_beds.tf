resource "aws_glue_catalog_table" "hospital_beds" {
  name          = "hospital_beds"
  database_name = var.lake_database
  table_type    = "EXTERNAL_TABLE"

  parameters = {
    classification  = "parquet"
    row_key         = "hospital_id"
    freshness_hours = "8"
  }

  storage_descriptor {
    location = "s3://${var.lake_bucket}/hospital_beds/"

    columns {
      name = "hospital_id"
      type = "string"
    }
    columns {
      name = "region"
      type = "string"
    }
    columns {
      name = "reported_at"
      type = "timestamp"
    }
    columns {
      name = "beds_available"
      type = "int"
    }
    columns {
      name = "icu_available"
      type = "int"
    }
  }

  partition_keys {
    name = "run"
    type = "string"
  }
}
