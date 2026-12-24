"""Source-to-target mapping and business rules, shown on the page and downloadable as Markdown."""

MAPPING = [
    ("ERP invoice export (CSV)", "invoice_id, line_no", "fact_invoice_line", "invoice_id",
     "Business key of a sale line, with line_no"),
    ("ERP invoice export (CSV)", "line_no", "fact_invoice_line", "line_no", "Cast to integer"),
    ("ERP invoice export (CSV)", "doc_type", "fact_invoice_line", "doc_type", "Invoice or CreditMemo"),
    ("ERP invoice export (CSV)", "customer_id", "fact_invoice_line", "source_customer_id",
     "Kept as delivered, so an unknown id can be traced"),
    ("ERP invoice export (CSV)", "amount", "fact_invoice_line", "amount",
     "DECIMAL(12,2); credit memos are stored negative"),
    ("ERP invoice export (CSV)", "qty", "fact_invoice_line", "qty", "Cast to integer"),
    ("ERP invoice export (CSV)", "item", "dim_item", "item", "One row per distinct item"),
    ("ERP invoice export (CSV)", "invoice_date", "dim_date", "full_date", "date_key is YYYYMMDD"),
    ("CRM accounts (REST API, JSON)", "account_id", "dim_customer", "customer_id",
     "Key 0 is reserved for Unknown"),
    ("CRM accounts (REST API, JSON)", "name", "dim_customer", "name", "As entered in CRM"),
    ("CRM accounts (REST API, JSON)", "industry", "dim_customer", "industry", "As entered in CRM"),
    ("CRM accounts (REST API, JSON)", "region", "dim_customer", "region", "As entered in CRM"),
]

RULES = {
    "newest_copy_only": ("Keep only the newest copy of each invoice line",
                         "A file sent twice must not add revenue."),
    "credits_subtract": ("Store credit memos as negative amounts",
                         "The ERP exports them as positive numbers."),
    "keep_unknown_customers": ("Keep sales with no CRM account under Unknown customer",
                               "Revenue is never dropped because master data is late."),
    "read_net_amount": ("Read net_amount as amount",
                        "The renamed column after the ERP upgrade."),
}


def markdown():
    out = ["# Data mapping and business rules", "", "| Source | Field | Target | Column | Rule |",
           "|---|---|---|---|---|"]
    out += [f"| {' | '.join(m)} |" for m in MAPPING]
    out += ["", "## Business rules", ""]
    out += [f"- **{title}.** {why}" for title, why in RULES.values()]
    out += ["- **Publish only on a clean reconciliation.** Each month must equal the general ledger.", ""]
    return "\n".join(out)
