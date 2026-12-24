module PavedRoad
  Tier = Struct.new(:key, :label, :objective, :latency_ms, :queue_latency_s)

  Service = Struct.new(:id, :name, :team, :tier, :does, :target, :rpm, :error_ratio, :p95_ms, :p95_growth,
                       :queue, :jobs_per_min, :job_seconds, :threads, :job_growth,
                       :runbook, :burn_alerts, :on_call, :incidents, keyword_init: true) do
    def tier_info = Catalog::TIERS.fetch(tier)
    def jobs? = !queue.nil?
  end

  # An incident is [days_ago, minutes, error_ratio].
  module Catalog
    TIERS = {
      "critical" => Tier.new("critical", "Critical: money or legal deadlines", 99.9, 800, 60),
      "standard" => Tier.new("standard", "Standard: daily work of users", 99.5, 1500, 300),
      "internal" => Tier.new("internal", "Internal and batch", 99.0, 3000, 1800)
    }.freeze

    def self.build(id, name, team, tier, does, **o)
      Service.new(id: id, name: name, team: team, tier: tier, does: does, target: TIERS[tier].objective,
                  runbook: true, burn_alerts: false, on_call: true, incidents: [], **o)
    end

    SERVICES = [
      build("ledger-api", "Ledger API", "Accounting", "critical", "Books entries and serves balances",
            rpm: 2400, error_ratio: 0.0002, p95_ms: 410, p95_growth: 0.01, burn_alerts: true,
            incidents: [[19, 25, 0.06]]),
      build("e-invoice-dispatch", "E-invoice dispatch", "Invoicing", "critical", "Sends invoices to the tax platform before the deadline",
            rpm: 320, error_ratio: 0.0004, p95_ms: 520, p95_growth: 0.02, queue: "einvoice",
            jobs_per_min: 540, job_seconds: 1.1, threads: 20, job_growth: 0.09,
            incidents: [[11, 40, 0.08], [3, 15, 0.12]]),
      build("bank-sync", "Bank feed sync", "Banking", "critical", "Imports bank transactions from partner banks",
            rpm: 900, error_ratio: 0.0019, p95_ms: 610, p95_growth: 0.015, queue: "bank_sync",
            jobs_per_min: 700, job_seconds: 2.4, threads: 64, job_growth: 0.03, runbook: false),
      build("payments", "Supplier payments", "Banking", "critical", "Initiates supplier transfers",
            rpm: 260, error_ratio: 0.0001, p95_ms: 480, p95_growth: 0.0, queue: "payments",
            jobs_per_min: 45, job_seconds: 0.8, threads: 6, job_growth: 0.02, burn_alerts: true,
            incidents: [[24, 12, 0.09]]),
      build("invoice-ocr", "Invoice OCR", "Invoicing", "standard", "Reads uploaded supplier invoices",
            rpm: 480, error_ratio: 0.0016, p95_ms: 900, p95_growth: 0.02, queue: "ocr",
            jobs_per_min: 260, job_seconds: 6.5, threads: 40, job_growth: 0.07,
            incidents: [[8, 90, 0.14]]),
      build("reconciliation", "Reconciliation", "Accounting", "standard", "Matches transactions to invoices",
            rpm: 610, error_ratio: 0.0011, p95_ms: 1120, p95_growth: 0.065, queue: "matching",
            jobs_per_min: 320, job_seconds: 1.8, threads: 32, job_growth: 0.04),
      build("firm-dashboard", "Accounting firm dashboard", "Firm portal", "standard", "Lists every client file for a firm",
            rpm: 750, error_ratio: 0.0008, p95_ms: 1190, p95_growth: 0.05, on_call: false),
      build("auth", "Sign-in", "Platform", "critical", "Sign-in and sessions",
            rpm: 1500, error_ratio: 0.0001, p95_ms: 190, p95_growth: 0.0, burn_alerts: true),
      build("exports", "Accounting exports", "Accounting", "internal", "Builds year-end export files",
            rpm: 40, error_ratio: 0.002, p95_ms: 2100, p95_growth: 0.01, queue: "exports",
            jobs_per_min: 12, job_seconds: 14.0, threads: 48, job_growth: 0.01, runbook: false, on_call: false),
      build("notifications", "Notifications", "Platform", "standard", "Email and in-app messages",
            rpm: 200, error_ratio: 0.0012, p95_ms: 340, p95_growth: 0.0, queue: "mailers",
            jobs_per_min: 400, job_seconds: 0.4, threads: 16, job_growth: 0.02,
            incidents: [[15, 30, 0.22]])
    ].freeze

    def self.find(id) = SERVICES.find { |s| s.id == id }
    def self.teams = SERVICES.map(&:team).uniq
  end
end
