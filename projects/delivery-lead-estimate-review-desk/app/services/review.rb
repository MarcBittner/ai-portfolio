# Review gate for pull requests that were written with AI assistance. Code finds the problems;
# a model may only phrase the mentoring note, and only if it names every finding.
module Review
  CODE = /\.(ex|exs|rb|dart)\z/
  TEST = %r{(\Atest/|\Aspec/|_test\.exs?\z|_test\.dart\z|_spec\.rb\z)}
  DEPS = %w[mix.exs Gemfile pubspec.yaml].freeze
  SENSITIVE = /(auth|migrat|payment|permission)/i
  SECRET = /(api[_-]?key|secret|password|token)\s*[=:]\s*["'][^"']{8,}["']/i

  PRS = [
    { id: "PR-41", title: "Add invoice CSV export", author: "Ben", ai: true, disclosed: true,
      files: [{ path: "lib/billing/export.ex", lines: 96 }, { path: "test/billing/export_test.exs", lines: 74 }],
      diff: "def to_csv(invoices), do: Enum.map(invoices, &row/1)" },
    { id: "PR-42", title: "Retry failed payments", author: "Cy", ai: true, disclosed: false,
      files: [{ path: "lib/payments/retry.ex", lines: 188 }, { path: "priv/repo/migrations/20261201_add_retries.exs", lines: 22 }],
      diff: "@processor_key \"sk_live_abcd1234efgh5678\"\ndef retry(p), do: Processor.charge(p, @processor_key)" },
    { id: "PR-43", title: "Sign-in screen with biometrics", author: "Cy", ai: true, disclosed: true,
      files: [{ path: "lib/screens/sign_in.dart", lines: 310 }, { path: "pubspec.yaml", lines: 3 }],
      diff: "dependencies:\n  local_auth_plus: ^0.4.1" },
    { id: "PR-44", title: "Paginate admin list", author: "Ana", ai: false, disclosed: true,
      files: [{ path: "app/controllers/admin_controller.rb", lines: 31 }, { path: "spec/admin_spec.rb", lines: 40 }],
      diff: "records.limit(page_size).offset(page * page_size)" }
  ].freeze

  FINDINGS = {
    secret: ["hard-coded secret", "block"], tests: ["code changed without tests", "changes"],
    size: ["more than 400 lines in one PR", "changes"], undisclosed: ["AI use not disclosed", "changes"],
    deps: ["new dependency", "staff"], sensitive: ["touches payments, auth or migrations", "staff"]
  }.freeze

  def self.findings(pr)
    paths = pr[:files].map { |f| f[:path] }
    f = []
    f << :secret if pr[:diff].match?(SECRET) || pr[:diff].match?(/sk_live_/)
    f << :tests if paths.any? { |p| p.match?(CODE) && !p.match?(TEST) } && paths.none? { |p| p.match?(TEST) }
    f << :size if pr[:files].sum { |x| x[:lines] } > 400
    f << :undisclosed if pr[:ai] && !pr[:disclosed]
    f << :deps if paths.any? { |p| DEPS.include?(File.basename(p)) }
    f << :sensitive if paths.any? { |p| p.match?(SENSITIVE) }
    f
  end

  def self.verdict(found)
    levels = found.map { |k| FINDINGS[k][1] }
    return "Blocked" if levels.include?("block")
    return "Changes requested" if levels.include?("changes")
    return "Staff review before merge" if levels.include?("staff")

    "Ready to merge"
  end

  def self.rule_note(pr, found)
    return "#{pr[:id]}: no findings. Merge after one normal read." if found.empty?

    "#{pr[:id]}: " + found.map { |k| FINDINGS[k][0] }.join("; ") + ". Fix these and ask #{pr[:author]} to walk you through what the tool wrote and what was changed by hand."
  end

  def self.call(pr, visitor: "")
    found = findings(pr)
    base = { "id" => pr[:id], "title" => pr[:title], "verdict" => verdict(found), "found" => found.map { |k| FINDINGS[k][0] } }
    note = rule_note(pr, found)
    source = "rule-written"
    unless found.empty?
      prompt = "Write two sentences of mentoring for #{pr[:author]} about #{pr[:id]}. Mention each finding by its exact words: #{base["found"].join("; ")}."
      reply = Gateway.chat("You are a staff engineer mentoring a developer on AI-assisted code. Be specific and kind.", prompt, visitor: visitor, max_tokens: 90)
      if reply && accepted?(reply.text, base["found"])
        note = reply.text.strip
        source = "model (#{reply.tier})"
      elsif reply
        source = "rule-written (the model's answer left out a finding)"
      end
    end
    base.merge("note" => note, "source" => source)
  end

  def self.accepted?(text, found)
    found.all? { |w| text.downcase.include?(w.downcase.split.first(2).join(" ")) }
  end
end
