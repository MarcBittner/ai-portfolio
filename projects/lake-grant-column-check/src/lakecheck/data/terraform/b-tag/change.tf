# Pull request: grant everything tagged maintenance
resource "aws_lakeformation_permissions" "platform_maintenance" {
  principal   = "arn:aws:iam::111122223333:role/platform_sync"
  permissions = ["SELECT"]

  lf_tag_policy {
    resource_type = "TABLE"

    expression {
      key    = "domain"
      values = ["maintenance"]
    }
  }
}
