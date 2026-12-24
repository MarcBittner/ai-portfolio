resource "aws_glue_catalog_table" "resource_requests" {
  name          = "resource_requests"
  database_name = var.lake_database
  table_type    = "EXTERNAL_TABLE"

  parameters = {
    classification  = "parquet"
    row_key         = "request_id"
    freshness_hours = "8"
  }

  storage_descriptor {
    location = "s3://${var.lake_bucket}/resource_requests/"

    columns {
      name = "request_id"
      type = "int"
    }
    columns {
      name = "county"
      type = "string"
    }
    columns {
      name = "item"
      type = "string"
    }
    columns {
      name = "quantity"
      type = "int"
    }
  }

  partition_keys {
    name = "run"
    type = "string"
  }
}
