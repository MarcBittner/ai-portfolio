require "net/http"
require "json"
require_relative "gate"

# The model only explains a verdict the gate already reached. Its text is shown when it passes the checks below.
module Reviewer
  SYSTEM = "You are a senior Rails reviewer. In at most 3 short sentences, tell the author why this code is slow " \
           "and what to change. Use only the facts given. Do not invent numbers. Plain text, no code blocks."

  module_function

  def facts(change, res)
    over = res[:checks].reject { |c| c[:ok] }.map { |c| "#{c[:label]}: #{c[:value]}, budget #{c[:budget]}" }
    ["Code:", change.head.strip, "Measured over budget: #{over.join('; ')}",
     (res[:seq_table] ? "Full table scan on #{res[:seq_table]}" : nil),
     (res[:repeated] ? "Same query shape ran #{res[:repeated]} times" : nil),
     "Known fix: #{change.fix_note}"].compact.join("\n")
  end

  def problem(text, facts)
    return "empty answer" if text.strip.empty?

    known = facts.delete(",_").scan(/\d+/)
    invented = text.delete(",_").scan(/\d+/) - known
    return "it stated a number the gate did not measure (#{invented.first})" if invented.any?
    return "it called the change safe to merge" if text.match?(/\b(looks good|lgtm|safe to merge|no (performance )?(issue|problem)s?)\b/i)

    nil
  end

  def template(change, res)
    over = res[:checks].reject { |c| c[:ok] }.map { |c| "#{c[:label].downcase} #{c[:value]} (budget #{c[:budget]})" }
    "This change goes over budget: #{over.join(', ')}. #{change.story} #{change.fix_note}"
  end

  def review(change, res, visitor: "")
    return { text: "Within every budget. Nothing to ask the author to change.", source: "gate" } if res[:passed]

    facts = facts(change, res)
    answer = ask(facts, visitor)
    why = problem(answer[:text], facts)
    return { text: answer[:text].strip, source: "model", label: answer[:label] } unless why

    { text: template(change, res), source: "template", note: "The model's draft was rejected because #{why}." }
  rescue StandardError => e
    warn "reviewer: #{e.class}: #{e.message}"
    { text: template(change, res), source: "template", note: "No model answered, so this is the built-in wording." }
  end

  def ask(facts, visitor)
    base = ENV["LLM_GATEWAY_URL"].to_s
    raise "LLM_GATEWAY_URL not set" if base.empty?

    uri = URI.parse(base.chomp("/") + "/v1/chat/completions")
    http = Net::HTTP.new(uri.host, uri.port)
    http.use_ssl = uri.scheme == "https"
    http.open_timeout = 10
    http.read_timeout = 60
    body = { messages: [{ role: "system", content: SYSTEM }, { role: "user", content: facts }], max_tokens: 140 }
    res = http.post(uri.path, JSON.generate(body), "content-type" => "application/json", "x-visitor-id" => visitor.to_s)
    raise "gateway #{res.code}" unless res.is_a?(Net::HTTPSuccess)

    data = JSON.parse(res.body)
    raise "gateway offline tier" if data["x_tier"] == "offline"

    { text: data.dig("choices", 0, "message", "content").to_s,
      label: data["x_label"] || data["model"] || data["x_tier"] }
  end
end
