resource "aws_lakeformation_permissions" "planner_maintenance" {
  principal   = "arn:aws:iam::111122223333:role/maintenance_planner"
  permissions = ["SELECT"]

  lf_tag_policy {
    resource_type = "TABLE"

    expression {
      key    = "domain"
      values = ["maintenance"]
    }
  }
}

resource "aws_lakeformation_permissions" "analyst_operations" {
  principal   = "arn:aws:iam::111122223333:role/field_analyst"
  permissions = ["SELECT"]

  lf_tag_policy {
    resource_type = "TABLE"

    expression {
      key    = "domain"
      values = ["operations"]
    }
  }
}

resource "aws_lakeformation_permissions" "finance" {
  principal   = "arn:aws:iam::111122223333:role/finance_analyst"
  permissions = ["SELECT"]

  lf_tag_policy {
    resource_type = "TABLE"

    expression {
      key    = "domain"
      values = ["finance"]
    }
  }
}

resource "aws_lakeformation_permissions" "sales" {
  principal   = "arn:aws:iam::111122223333:role/sales_desk"
  permissions = ["SELECT"]

  lf_tag_policy {
    resource_type = "TABLE"

    expression {
      key    = "domain"
      values = ["sales"]
    }

    expression {
      key    = "sensitivity"
      values = ["open", "internal"]
    }
  }
}

resource "aws_lakeformation_permissions" "support" {
  principal   = "arn:aws:iam::111122223333:role/support_desk"
  permissions = ["SELECT"]

  lf_tag_policy {
    resource_type = "TABLE"

    expression {
      key    = "domain"
      values = ["customers"]
    }

    expression {
      key    = "sensitivity"
      values = ["internal"]
    }
  }
}

resource "aws_lakeformation_permissions" "payroll" {
  principal   = "arn:aws:iam::111122223333:role/payroll_clerk"
  permissions = ["SELECT"]

  table {
    database_name = "hr"
    name          = "payroll"
  }
}
