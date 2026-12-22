require "json"
require "net/http"

# A model writes the explanation; code checks it before anyone reads it. Models suggest wrong fixes, so the fix is never theirs.
module Explainer
  SYSTEM = "You explain one code scanner finding to the developer who wrote the code. " \
           "In at most two plain sentences say what an attacker or a user could make go wrong. " \
           "Name the file. Do not suggest a fix: a reviewed fix is already on screen.".freeze
  DISMISSIVE = /false positive|is safe|not a (real )?(risk|problem|issue)|can be ignored/i
  OWN_FIX = /\b(to fix|to prevent|you should|we should|instead|consider|recommend)\b/i

  module_function

  def explain(finding)
    return template(finding, "No model is configured") if ENV["LLM_GATEWAY_URL"].to_s.empty?

    text = ask(finding)
    fault = check(finding, text)
    fault ? template(finding, "The model's answer #{fault}") : { text: text, source: "Written by a model, checked by code." }
  rescue StandardError => e
    template(finding, "The model did not answer (#{e.class.name.split('::').last})")
  end

  def check(finding, text)
    return "was empty" if text.empty?
    return "was too long" if text.length > 700
    return "did not name the file" unless text.include?(File.basename(finding.path))

    return "played the finding down" if text.match?(DISMISSIVE)

    "proposed its own fix" if text.match?(OWN_FIX)
  end

  def template(finding, why)
    { text: "#{finding.title} at #{finding.path}:#{finding.line}. #{finding.advice}", source: "#{why}, so this is the scanner's own advice." }
  end

  def ask(finding)
    uri = URI(ENV.fetch("LLM_GATEWAY_URL").chomp("/") + "/v1/chat/completions")
    req = Net::HTTP::Post.new(uri, "content-type" => "application/json")
    req.body = JSON.generate(max_tokens: 200, temperature: 0, messages: [
      { role: "system", content: SYSTEM },
      { role: "user", content: "Finding: #{finding.title} (#{finding.severity}) in #{finding.path} line #{finding.line}\n#{finding.code}" }
    ])
    res = Net::HTTP.start(uri.host, uri.port, use_ssl: uri.scheme == "https", open_timeout: 5, read_timeout: 30) { |h| h.request(req) }
    res.value
    JSON.parse(res.body).dig("choices", 0, "message", "content").to_s.strip
  end
end
