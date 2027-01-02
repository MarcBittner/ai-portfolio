resource "aws_lakeformation_lf_tag" "domain" {
  key    = "domain"
  values = ["maintenance", "customers", "sales", "finance", "people", "operations"]
}

resource "aws_lakeformation_lf_tag" "sensitivity" {
  key    = "sensitivity"
  values = ["open", "internal", "personal"]
}

resource "aws_lakeformation_lf_tag" "sharing" {
  key    = "sharing"
  values = ["platform"]
}

resource "aws_lakeformation_resource_lf_tags" "maintenance" {
  database {
    name = "maintenance"
  }

  lf_tag {
    key   = "domain"
    value = "maintenance"
  }

  lf_tag {
    key   = "sensitivity"
    value = "internal"
  }
}

resource "aws_lakeformation_resource_lf_tags" "maintenance_repair_orders_personal" {
  table_with_columns {
    database_name = "maintenance"
    name          = "repair_orders"
    column_names  = ["technician_name", "technician_phone", "site_contact"]
  }

  lf_tag {
    key   = "sensitivity"
    value = "personal"
  }
}

resource "aws_lakeformation_resource_lf_tags" "maintenance_fault_codes_open" {
  table_with_columns {
    database_name = "maintenance"
    name          = "fault_codes"
    column_names  = ["fault_code", "label", "system", "advice"]
  }

  lf_tag {
    key   = "sensitivity"
    value = "open"
  }
}

resource "aws_lakeformation_resource_lf_tags" "customers" {
  database {
    name = "customers"
  }

  lf_tag {
    key   = "domain"
    value = "customers"
  }

  lf_tag {
    key   = "sensitivity"
    value = "internal"
  }
}

resource "aws_lakeformation_resource_lf_tags" "customers_sites_personal" {
  table_with_columns {
    database_name = "customers"
    name          = "sites"
    column_names  = ["site_manager_name", "site_manager_phone"]
  }

  lf_tag {
    key   = "sensitivity"
    value = "personal"
  }
}

resource "aws_lakeformation_resource_lf_tags" "customers_contacts_personal" {
  table_with_columns {
    database_name = "customers"
    name          = "contacts"
    column_names  = ["contact_name", "phone", "email", "birth_date"]
  }

  lf_tag {
    key   = "sensitivity"
    value = "personal"
  }
}

resource "aws_lakeformation_resource_lf_tags" "sales" {
  database {
    name = "sales"
  }

  lf_tag {
    key   = "domain"
    value = "sales"
  }

  lf_tag {
    key   = "sensitivity"
    value = "internal"
  }
}

resource "aws_lakeformation_resource_lf_tags" "sales_price_list_open" {
  table_with_columns {
    database_name = "sales"
    name          = "price_list"
    column_names  = ["part_no", "description", "list_price", "currency", "valid_from", "valid_to", "family", "unit"]
  }

  lf_tag {
    key   = "sensitivity"
    value = "open"
  }
}

resource "aws_lakeformation_resource_lf_tags" "sales_leads_personal" {
  table_with_columns {
    database_name = "sales"
    name          = "leads"
    column_names  = ["lead_name", "lead_phone", "lead_email"]
  }

  lf_tag {
    key   = "sensitivity"
    value = "personal"
  }
}

resource "aws_lakeformation_resource_lf_tags" "finance" {
  database {
    name = "finance"
  }

  lf_tag {
    key   = "domain"
    value = "finance"
  }

  lf_tag {
    key   = "sensitivity"
    value = "internal"
  }
}

resource "aws_lakeformation_resource_lf_tags" "hr" {
  database {
    name = "hr"
  }

  lf_tag {
    key   = "domain"
    value = "people"
  }

  lf_tag {
    key   = "sensitivity"
    value = "internal"
  }
}

resource "aws_lakeformation_resource_lf_tags" "hr_employees_personal" {
  table_with_columns {
    database_name = "hr"
    name          = "employees"
    column_names  = ["full_name", "home_address", "phone", "birth_date"]
  }

  lf_tag {
    key   = "sensitivity"
    value = "personal"
  }
}

resource "aws_lakeformation_resource_lf_tags" "hr_payroll_personal" {
  table_with_columns {
    database_name = "hr"
    name          = "payroll"
    column_names  = ["iban", "gross_pay", "tax_number"]
  }

  lf_tag {
    key   = "sensitivity"
    value = "personal"
  }
}

resource "aws_lakeformation_resource_lf_tags" "hr_absences_personal" {
  table_with_columns {
    database_name = "hr"
    name          = "absences"
    column_names  = ["reason_note"]
  }

  lf_tag {
    key   = "sensitivity"
    value = "personal"
  }
}

resource "aws_lakeformation_resource_lf_tags" "hr_certifications_personal" {
  table_with_columns {
    database_name = "hr"
    name          = "certifications"
    column_names  = ["holder_name"]
  }

  lf_tag {
    key   = "sensitivity"
    value = "personal"
  }
}

resource "aws_lakeformation_resource_lf_tags" "operations" {
  database {
    name = "operations"
  }

  lf_tag {
    key   = "domain"
    value = "operations"
  }

  lf_tag {
    key   = "sensitivity"
    value = "internal"
  }
}
