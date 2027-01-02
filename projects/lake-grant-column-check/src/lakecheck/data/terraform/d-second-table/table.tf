locals {
  shared_columns = [
    ["order_id", "int"], ["pump_id", "int"], ["site_id", "int"],
    ["opened_on", "date"], ["due_on", "date"], ["status", "string"],
    ["priority", "string"], ["fault_code", "string"], ["labour_hours", "double"],
    ["parts_cost", "double"], ["next_service_on", "date"],
  ]
}

resource "aws_glue_catalog_table" "maintenance_repair_orders_shared" {
  database_name = "maintenance"
  name          = "repair_orders_shared"

  storage_descriptor {
    location = "s3://pump-lake-example/maintenance/repair_orders_shared/"
    dynamic "columns" {
      for_each = local.shared_columns
      content {
        name = columns.value[0]
        type = columns.value[1]
      }
    }
  }
}
