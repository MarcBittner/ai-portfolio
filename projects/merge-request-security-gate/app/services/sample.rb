# Invented project, people and code. Two findings already on main show that old debt does not block new work.
module Sample
  JOBS = [%w[build compile], %w[test rspec], %w[test jest], %w[security sast], %w[security secret_detection], %w[security dependency_scanning]].freeze

  OLD = { fingerprint: "dep-rexml-old", scanner: "Dependency scanning", severity: "high", title: "Old rexml version with a denial of service flaw",
          path: "Gemfile.lock", line: 212, code: "rexml (3.2.5)", fixed_code: "rexml (3.3.9)", advice: "Upgrade rexml to 3.3.9 or later." }.freeze

  REQUESTS = [
    { iid: 41, title: "Add CSV export for invoices", author: "Sam Ortiz", source_branch: "invoice-csv-export", head_sha: "a1f09c2e",
      findings: [
        { fingerprint: "sast-sqli-export", scanner: "SAST", severity: "critical", title: "SQL injection through the sort parameter",
          path: "app/finders/invoices_finder.rb", line: 18, code: "scope.order(\"#{'#'}{params[:sort]} desc\")",
          fixed_code: "scope.order(SORTABLE.fetch(params[:sort], :created_at) => :desc)",
          advice: "Choose the sort column from an allow list. Never put a request parameter into SQL text." },
        OLD
      ] },
    { iid: 42, title: "Cache exchange rates for an hour", author: "Priya Nair", source_branch: "rate-cache", head_sha: "7be4d310",
      fail: { "rspec" => "1 example failed: expected yesterday's rate to expire" }, findings: [OLD] },
    { iid: 43, title: "Show the due date on the invoice list", author: "Lee Chen", source_branch: "due-date-column", head_sha: "c05e8a91", findings: [OLD] },
    { iid: 44, title: "Add a sandbox payment provider", author: "Sam Ortiz", source_branch: "sandbox-provider", head_sha: "3d92fb67",
      findings: [
        { fingerprint: "secret-sandbox-key", scanner: "Secret detection", severity: "high", title: "API key committed in a fixture",
          path: "spec/fixtures/provider.yml", line: 4, code: "api_key: sk_sandbox_EXAMPLE_ONLY", fixed_code: "api_key: <%= ENV[\"SANDBOX_KEY\"] %>",
          advice: "Read the key from the environment, and revoke it if it was ever real." },
        { fingerprint: "sast-log-pii", scanner: "SAST", severity: "medium", title: "Customer email written to the log",
          path: "app/services/charge_service.rb", line: 31, code: "logger.info(\"charging #{'#'}{customer.email}\")",
          fixed_code: "logger.info(\"charging customer #{'#'}{customer.id}\")", advice: "Log the record id, not personal data." }
      ] }
  ].freeze

  module_function

  def load!
    MergeRequest.transaction do
      # Serialises two visitors pressing reset at once.
      MergeRequest.connection.execute("LOCK TABLE merge_requests IN EXCLUSIVE MODE")
      [Event, Approval, Finding, Job, MergeRequest, TargetFinding].each(&:delete_all)
      TargetFinding.create!(fingerprint: OLD[:fingerprint])
      REQUESTS.each { |r| create(r) }
    end
  end

  def create(spec)
    mr = MergeRequest.create!(spec.except(:findings, :fail))
    JOBS.each do |stage, name|
      error = spec.dig(:fail, name)
      mr.jobs.create!(stage: stage, name: name, status: error ? "failed" : "passed", detail: error)
    end
    spec[:findings].each { |f| mr.findings.create!(f) }
    mr.record!(spec[:author], "opened from #{mr.source_branch}")
  end
end
