resource "aws_glue_catalog_database" "maintenance" {
  name = "maintenance"
}

resource "aws_glue_catalog_table" "maintenance_repair_orders" {
  database_name = "maintenance"
  name          = "repair_orders"

  storage_descriptor {
    location = "s3://pump-lake-example/maintenance/repair_orders/"

    columns {
      name = "order_id"
      type = "int"
    }

    columns {
      name = "pump_id"
      type = "int"
    }

    columns {
      name = "site_id"
      type = "int"
    }

    columns {
      name = "opened_on"
      type = "date"
    }

    columns {
      name = "due_on"
      type = "date"
    }

    columns {
      name = "status"
      type = "string"
    }

    columns {
      name = "priority"
      type = "string"
    }

    columns {
      name = "fault_code"
      type = "string"
    }

    columns {
      name = "labour_hours"
      type = "double"
    }

    columns {
      name = "parts_cost"
      type = "double"
    }

    columns {
      name = "next_service_on"
      type = "date"
    }

    columns {
      name = "technician_name"
      type = "string"
    }

    columns {
      name = "technician_phone"
      type = "string"
    }

    columns {
      name = "site_contact"
      type = "string"
    }
  }
}

resource "aws_glue_catalog_table" "maintenance_pump_assets" {
  database_name = "maintenance"
  name          = "pump_assets"

  storage_descriptor {
    location = "s3://pump-lake-example/maintenance/pump_assets/"

    columns {
      name = "pump_id"
      type = "int"
    }

    columns {
      name = "site_id"
      type = "int"
    }

    columns {
      name = "model"
      type = "string"
    }

    columns {
      name = "serial_number"
      type = "string"
    }

    columns {
      name = "installed_on"
      type = "date"
    }

    columns {
      name = "rated_flow"
      type = "double"
    }

    columns {
      name = "rated_head"
      type = "double"
    }

    columns {
      name = "motor_kw"
      type = "double"
    }

    columns {
      name = "warranty_until"
      type = "date"
    }
  }
}

resource "aws_glue_catalog_table" "maintenance_service_intervals" {
  database_name = "maintenance"
  name          = "service_intervals"

  storage_descriptor {
    location = "s3://pump-lake-example/maintenance/service_intervals/"

    columns {
      name = "model"
      type = "string"
    }

    columns {
      name = "interval_months"
      type = "int"
    }

    columns {
      name = "checklist_code"
      type = "string"
    }

    columns {
      name = "parts_kit"
      type = "string"
    }

    columns {
      name = "estimated_hours"
      type = "double"
    }

    columns {
      name = "valid_from"
      type = "date"
    }

    columns {
      name = "valid_to"
      type = "date"
    }

    columns {
      name = "approved_rev"
      type = "string"
    }
  }
}

resource "aws_glue_catalog_table" "maintenance_parts_used" {
  database_name = "maintenance"
  name          = "parts_used"

  storage_descriptor {
    location = "s3://pump-lake-example/maintenance/parts_used/"

    columns {
      name = "order_id"
      type = "int"
    }

    columns {
      name = "part_no"
      type = "string"
    }

    columns {
      name = "description"
      type = "string"
    }

    columns {
      name = "quantity"
      type = "int"
    }

    columns {
      name = "unit_cost"
      type = "double"
    }

    columns {
      name = "van_id"
      type = "int"
    }

    columns {
      name = "batch"
      type = "string"
    }

    columns {
      name = "used_on"
      type = "date"
    }
  }
}

resource "aws_glue_catalog_table" "maintenance_fault_codes" {
  database_name = "maintenance"
  name          = "fault_codes"

  storage_descriptor {
    location = "s3://pump-lake-example/maintenance/fault_codes/"

    columns {
      name = "fault_code"
      type = "string"
    }

    columns {
      name = "label"
      type = "string"
    }

    columns {
      name = "severity"
      type = "int"
    }

    columns {
      name = "system"
      type = "string"
    }

    columns {
      name = "advice"
      type = "string"
    }

    columns {
      name = "updated_on"
      type = "date"
    }

    columns {
      name = "retired"
      type = "int"
    }
  }
}

resource "aws_glue_catalog_database" "customers" {
  name = "customers"
}

resource "aws_glue_catalog_table" "customers_accounts" {
  database_name = "customers"
  name          = "accounts"

  storage_descriptor {
    location = "s3://pump-lake-example/customers/accounts/"

    columns {
      name = "account_id"
      type = "int"
    }

    columns {
      name = "account_name"
      type = "string"
    }

    columns {
      name = "segment"
      type = "string"
    }

    columns {
      name = "region"
      type = "string"
    }

    columns {
      name = "opened_on"
      type = "date"
    }

    columns {
      name = "credit_band"
      type = "string"
    }

    columns {
      name = "status"
      type = "string"
    }

    columns {
      name = "owner_team"
      type = "string"
    }

    columns {
      name = "currency"
      type = "string"
    }
  }
}

resource "aws_glue_catalog_table" "customers_sites" {
  database_name = "customers"
  name          = "sites"

  storage_descriptor {
    location = "s3://pump-lake-example/customers/sites/"

    columns {
      name = "site_id"
      type = "int"
    }

    columns {
      name = "account_id"
      type = "int"
    }

    columns {
      name = "town"
      type = "string"
    }

    columns {
      name = "postcode_area"
      type = "string"
    }

    columns {
      name = "pump_count"
      type = "int"
    }

    columns {
      name = "access_note"
      type = "string"
    }

    columns {
      name = "site_manager_name"
      type = "string"
    }

    columns {
      name = "site_manager_phone"
      type = "string"
    }

    columns {
      name = "visit_window"
      type = "string"
    }
  }
}

resource "aws_glue_catalog_table" "customers_contacts" {
  database_name = "customers"
  name          = "contacts"

  storage_descriptor {
    location = "s3://pump-lake-example/customers/contacts/"

    columns {
      name = "contact_id"
      type = "int"
    }

    columns {
      name = "account_id"
      type = "int"
    }

    columns {
      name = "contact_name"
      type = "string"
    }

    columns {
      name = "phone"
      type = "string"
    }

    columns {
      name = "email"
      type = "string"
    }

    columns {
      name = "birth_date"
      type = "string"
    }

    columns {
      name = "role_title"
      type = "string"
    }

    columns {
      name = "preferred_channel"
      type = "string"
    }

    columns {
      name = "consent_on"
      type = "date"
    }
  }
}

resource "aws_glue_catalog_table" "customers_contracts" {
  database_name = "customers"
  name          = "contracts"

  storage_descriptor {
    location = "s3://pump-lake-example/customers/contracts/"

    columns {
      name = "contract_id"
      type = "int"
    }

    columns {
      name = "account_id"
      type = "int"
    }

    columns {
      name = "starts_on"
      type = "date"
    }

    columns {
      name = "ends_on"
      type = "date"
    }

    columns {
      name = "tier"
      type = "string"
    }

    columns {
      name = "annual_value"
      type = "double"
    }

    columns {
      name = "response_hours"
      type = "int"
    }

    columns {
      name = "renewal_state"
      type = "string"
    }

    columns {
      name = "signed_on"
      type = "date"
    }
  }
}

resource "aws_glue_catalog_database" "sales" {
  name = "sales"
}

resource "aws_glue_catalog_table" "sales_quotes" {
  database_name = "sales"
  name          = "quotes"

  storage_descriptor {
    location = "s3://pump-lake-example/sales/quotes/"

    columns {
      name = "quote_id"
      type = "int"
    }

    columns {
      name = "account_id"
      type = "int"
    }

    columns {
      name = "quoted_on"
      type = "date"
    }

    columns {
      name = "amount"
      type = "double"
    }

    columns {
      name = "margin"
      type = "double"
    }

    columns {
      name = "status"
      type = "string"
    }

    columns {
      name = "valid_until"
      type = "date"
    }

    columns {
      name = "channel"
      type = "string"
    }
  }
}

resource "aws_glue_catalog_table" "sales_orders" {
  database_name = "sales"
  name          = "orders"

  storage_descriptor {
    location = "s3://pump-lake-example/sales/orders/"

    columns {
      name = "order_id"
      type = "int"
    }

    columns {
      name = "quote_id"
      type = "int"
    }

    columns {
      name = "placed_on"
      type = "date"
    }

    columns {
      name = "amount"
      type = "double"
    }

    columns {
      name = "ship_state"
      type = "string"
    }

    columns {
      name = "region"
      type = "string"
    }

    columns {
      name = "channel"
      type = "string"
    }

    columns {
      name = "closed_on"
      type = "date"
    }
  }
}

resource "aws_glue_catalog_table" "sales_price_list" {
  database_name = "sales"
  name          = "price_list"

  storage_descriptor {
    location = "s3://pump-lake-example/sales/price_list/"

    columns {
      name = "part_no"
      type = "string"
    }

    columns {
      name = "description"
      type = "string"
    }

    columns {
      name = "list_price"
      type = "double"
    }

    columns {
      name = "currency"
      type = "string"
    }

    columns {
      name = "valid_from"
      type = "date"
    }

    columns {
      name = "valid_to"
      type = "date"
    }

    columns {
      name = "family"
      type = "string"
    }

    columns {
      name = "unit"
      type = "string"
    }
  }
}

resource "aws_glue_catalog_table" "sales_leads" {
  database_name = "sales"
  name          = "leads"

  storage_descriptor {
    location = "s3://pump-lake-example/sales/leads/"

    columns {
      name = "lead_id"
      type = "int"
    }

    columns {
      name = "lead_name"
      type = "string"
    }

    columns {
      name = "lead_phone"
      type = "string"
    }

    columns {
      name = "lead_email"
      type = "string"
    }

    columns {
      name = "source"
      type = "string"
    }

    columns {
      name = "interest"
      type = "string"
    }

    columns {
      name = "stage"
      type = "string"
    }

    columns {
      name = "created_on"
      type = "date"
    }

    columns {
      name = "score"
      type = "int"
    }
  }
}

resource "aws_glue_catalog_database" "finance" {
  name = "finance"
}

resource "aws_glue_catalog_table" "finance_invoices" {
  database_name = "finance"
  name          = "invoices"

  storage_descriptor {
    location = "s3://pump-lake-example/finance/invoices/"

    columns {
      name = "invoice_id"
      type = "int"
    }

    columns {
      name = "account_id"
      type = "int"
    }

    columns {
      name = "issued_on"
      type = "date"
    }

    columns {
      name = "due_on"
      type = "date"
    }

    columns {
      name = "amount"
      type = "double"
    }

    columns {
      name = "tax"
      type = "double"
    }

    columns {
      name = "status"
      type = "string"
    }

    columns {
      name = "currency"
      type = "string"
    }

    columns {
      name = "paid_on"
      type = "date"
    }
  }
}

resource "aws_glue_catalog_table" "finance_payments" {
  database_name = "finance"
  name          = "payments"

  storage_descriptor {
    location = "s3://pump-lake-example/finance/payments/"

    columns {
      name = "payment_id"
      type = "int"
    }

    columns {
      name = "invoice_id"
      type = "int"
    }

    columns {
      name = "received_on"
      type = "date"
    }

    columns {
      name = "amount"
      type = "double"
    }

    columns {
      name = "method"
      type = "string"
    }

    columns {
      name = "bank_batch"
      type = "string"
    }

    columns {
      name = "reversed"
      type = "int"
    }

    columns {
      name = "currency"
      type = "string"
    }
  }
}

resource "aws_glue_catalog_table" "finance_ledger" {
  database_name = "finance"
  name          = "ledger"

  storage_descriptor {
    location = "s3://pump-lake-example/finance/ledger/"

    columns {
      name = "entry_id"
      type = "int"
    }

    columns {
      name = "booked_on"
      type = "date"
    }

    columns {
      name = "account_code"
      type = "string"
    }

    columns {
      name = "debit"
      type = "double"
    }

    columns {
      name = "credit"
      type = "double"
    }

    columns {
      name = "cost_center"
      type = "string"
    }

    columns {
      name = "period"
      type = "string"
    }

    columns {
      name = "source_doc"
      type = "string"
    }
  }
}

resource "aws_glue_catalog_table" "finance_cost_centers" {
  database_name = "finance"
  name          = "cost_centers"

  storage_descriptor {
    location = "s3://pump-lake-example/finance/cost_centers/"

    columns {
      name = "cost_center"
      type = "string"
    }

    columns {
      name = "label"
      type = "string"
    }

    columns {
      name = "manager_role"
      type = "string"
    }

    columns {
      name = "budget"
      type = "double"
    }

    columns {
      name = "year"
      type = "int"
    }

    columns {
      name = "region"
      type = "string"
    }

    columns {
      name = "active"
      type = "int"
    }

    columns {
      name = "code_group"
      type = "string"
    }
  }
}

resource "aws_glue_catalog_database" "hr" {
  name = "hr"
}

resource "aws_glue_catalog_table" "hr_employees" {
  database_name = "hr"
  name          = "employees"

  storage_descriptor {
    location = "s3://pump-lake-example/hr/employees/"

    columns {
      name = "employee_id"
      type = "int"
    }

    columns {
      name = "full_name"
      type = "string"
    }

    columns {
      name = "home_address"
      type = "string"
    }

    columns {
      name = "phone"
      type = "string"
    }

    columns {
      name = "birth_date"
      type = "string"
    }

    columns {
      name = "team"
      type = "string"
    }

    columns {
      name = "job_grade"
      type = "string"
    }

    columns {
      name = "hired_on"
      type = "date"
    }

    columns {
      name = "depot"
      type = "string"
    }
  }
}

resource "aws_glue_catalog_table" "hr_payroll" {
  database_name = "hr"
  name          = "payroll"

  storage_descriptor {
    location = "s3://pump-lake-example/hr/payroll/"

    columns {
      name = "employee_id"
      type = "int"
    }

    columns {
      name = "period"
      type = "string"
    }

    columns {
      name = "iban"
      type = "string"
    }

    columns {
      name = "gross_pay"
      type = "double"
    }

    columns {
      name = "tax_number"
      type = "string"
    }

    columns {
      name = "overtime_hours"
      type = "double"
    }

    columns {
      name = "currency"
      type = "string"
    }

    columns {
      name = "run_on"
      type = "date"
    }
  }
}

resource "aws_glue_catalog_table" "hr_absences" {
  database_name = "hr"
  name          = "absences"

  storage_descriptor {
    location = "s3://pump-lake-example/hr/absences/"

    columns {
      name = "employee_id"
      type = "int"
    }

    columns {
      name = "from_day"
      type = "date"
    }

    columns {
      name = "to_day"
      type = "date"
    }

    columns {
      name = "kind"
      type = "string"
    }

    columns {
      name = "reason_note"
      type = "string"
    }

    columns {
      name = "approved"
      type = "int"
    }

    columns {
      name = "hours"
      type = "double"
    }

    columns {
      name = "cover_team"
      type = "string"
    }
  }
}

resource "aws_glue_catalog_table" "hr_certifications" {
  database_name = "hr"
  name          = "certifications"

  storage_descriptor {
    location = "s3://pump-lake-example/hr/certifications/"

    columns {
      name = "employee_id"
      type = "int"
    }

    columns {
      name = "holder_name"
      type = "string"
    }

    columns {
      name = "course"
      type = "string"
    }

    columns {
      name = "passed_on"
      type = "date"
    }

    columns {
      name = "valid_until"
      type = "date"
    }

    columns {
      name = "provider_code"
      type = "string"
    }

    columns {
      name = "level"
      type = "int"
    }

    columns {
      name = "renewal_due"
      type = "int"
    }
  }
}

resource "aws_glue_catalog_database" "operations" {
  name = "operations"
}

resource "aws_glue_catalog_table" "operations_pump_readings" {
  database_name = "operations"
  name          = "pump_readings"

  storage_descriptor {
    location = "s3://pump-lake-example/operations/pump_readings/"

    columns {
      name = "pump_id"
      type = "int"
    }

    columns {
      name = "read_at"
      type = "timestamp"
    }

    columns {
      name = "flow"
      type = "double"
    }

    columns {
      name = "head"
      type = "double"
    }

    columns {
      name = "power_kw"
      type = "double"
    }

    columns {
      name = "vibration"
      type = "double"
    }

    columns {
      name = "temperature"
      type = "double"
    }

    columns {
      name = "run_hours"
      type = "double"
    }

    columns {
      name = "state"
      type = "string"
    }
  }
}

resource "aws_glue_catalog_table" "operations_vibration_alerts" {
  database_name = "operations"
  name          = "vibration_alerts"

  storage_descriptor {
    location = "s3://pump-lake-example/operations/vibration_alerts/"

    columns {
      name = "alert_id"
      type = "int"
    }

    columns {
      name = "pump_id"
      type = "int"
    }

    columns {
      name = "raised_at"
      type = "timestamp"
    }

    columns {
      name = "peak"
      type = "double"
    }

    columns {
      name = "band"
      type = "string"
    }

    columns {
      name = "cleared_at"
      type = "timestamp"
    }

    columns {
      name = "action_code"
      type = "string"
    }

    columns {
      name = "severity"
      type = "int"
    }
  }
}

resource "aws_glue_catalog_table" "operations_van_stock" {
  database_name = "operations"
  name          = "van_stock"

  storage_descriptor {
    location = "s3://pump-lake-example/operations/van_stock/"

    columns {
      name = "van_id"
      type = "int"
    }

    columns {
      name = "part_no"
      type = "string"
    }

    columns {
      name = "on_hand"
      type = "int"
    }

    columns {
      name = "minimum"
      type = "int"
    }

    columns {
      name = "last_count_on"
      type = "date"
    }

    columns {
      name = "depot"
      type = "string"
    }

    columns {
      name = "bin"
      type = "string"
    }

    columns {
      name = "reorder"
      type = "int"
    }

    columns {
      name = "reserved"
      type = "int"
    }
  }
}
