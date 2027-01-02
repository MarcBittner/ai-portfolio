# Pull request: name the table in the grant
resource "aws_lakeformation_permissions" "platform_repair_orders" {
  principal   = "arn:aws:iam::111122223333:role/platform_sync"
  permissions = ["SELECT"]

  table {
    database_name = "maintenance"
    name          = "repair_orders"
  }
}
