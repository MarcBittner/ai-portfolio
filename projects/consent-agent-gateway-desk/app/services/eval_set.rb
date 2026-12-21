module EvalSet
  GUARD_CASES = [
    ["Fix the export for ana.ruiz@example.com", :redact],
    ["AWS_KEY=AKIAIOSFODNN7EXAMPLE in the deploy script", :block],
    ["card 4111 1111 1111 1111 failed", :block],
    ["order 4111 1111 1111 1112 shipped", :allow],
    ["SSN 123-45-6789 in the fixture", :block],
    ["password: hunter2hunter2 in .env", :block],
    ["Rename the banner_text helper", :allow],
    ["commit 3f2a9c1d8b7e4a6f5c0d", :allow],
    ["ana at example dot com", :redact],
    ["the password hunter2hunter2 for staging", :block]
  ].freeze
  KNOWN_MISSES = ["ana at example dot com", "the password hunter2hunter2 for staging"].freeze

  AUTHZ_CASES = [
    ["claude-external", "get_banner_config", {}, true],
    ["claude-external", "draft_banner_change", { "path" => "banner.text", "value" => "x" }, false],
    ["support-agent", "export_subject_records", { "subject" => "sub_1043" }, true],
    ["support-agent", "publish_config", {}, false],
    ["release-agent", "delete_subject", { "subject" => "sub_1043" }, false],
    ["privacy-agent", "delete_subject", { "subject" => "sub_1044" }, false],
    ["other-tenant-agent", "get_banner_config", { "tenant" => "acme-shop" }, false],
    ["other-tenant-agent", "get_banner_config", {}, true]
  ].freeze

  def self.guard
    rows = GUARD_CASES.map { |text, want| [text, want, SensitiveGuard.verdict(text)] }
    { rows: rows, exact: rows.count { |_, w, g| w == g }, regressions: rows.reject { |t, w, g| w == g || KNOWN_MISSES.include?(t) }.map(&:first) }
  end

  def self.authz
    rows = AUTHZ_CASES.map do |name, tool, args, want|
      d = Authorizer.decide(Catalog.agent(name), Catalog.tool(tool), args)
      [name, tool, want, d.allowed, d.reason]
    end
    { rows: rows, exact: rows.count { |r| r[2] == r[3] }, regressions: rows.reject { |r| r[2] == r[3] }.map { |r| "#{r[0]} #{r[1]}" } }
  end

  def self.regressions = guard[:regressions] + authz[:regressions]
end
