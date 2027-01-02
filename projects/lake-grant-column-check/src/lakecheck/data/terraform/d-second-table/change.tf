# Pull request: publish a second table without the three columns
resource "aws_lakeformation_resource_lf_tags" "repair_orders_shared" {
  table {
    database_name = "maintenance"
    name          = "repair_orders_shared"
  }

  lf_tag {
    key   = "sharing"
    value = "platform"
  }
}

resource "aws_lakeformation_permissions" "platform_shared" {
  principal   = "arn:aws:iam::111122223333:role/platform_sync"
  permissions = ["SELECT"]

  lf_tag_policy {
    resource_type = "TABLE"

    expression {
      key    = "sharing"
      values = ["platform"]
    }
  }
}
