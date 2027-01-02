# Pull request: grant what is tagged maintenance AND internal
resource "aws_lakeformation_permissions" "platform_internal" {
  principal   = "arn:aws:iam::111122223333:role/platform_sync"
  permissions = ["SELECT"]

  lf_tag_policy {
    resource_type = "TABLE"

    expression {
      key    = "domain"
      values = ["maintenance"]
    }

    expression {
      key    = "sensitivity"
      values = ["internal"]
    }
  }
}
