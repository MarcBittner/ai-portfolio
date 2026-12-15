require "json"
require "net/http"

module Llm
  module_function

  def available? = ENV["LLM_GATEWAY_URL"].present?

  ATTENDANCE_INSTRUCTION = "You write one warm sentence for a parent from attendance facts. Use only the numbers given. Reply with the sentence only.".freeze

  def rewrite(facts_text, instruction: ATTENDANCE_INSTRUCTION, max_tokens: 60)
    uri = URI(ENV.fetch("LLM_GATEWAY_URL").chomp("/") + "/v1/chat/completions")
    req = Net::HTTP::Post.new(uri, "content-type" => "application/json")
    req.body = JSON.generate(
      messages: [{ role: "system", content: instruction },
                 { role: "user", content: facts_text }],
      max_tokens: max_tokens, temperature: 0
    )
    res = Net::HTTP.start(uri.host, uri.port, use_ssl: uri.scheme == "https", read_timeout: 20, open_timeout: 5) { |h| h.request(req) }
    return nil unless res.is_a?(Net::HTTPSuccess)

    JSON.parse(res.body).dig("choices", 0, "message", "content").to_s.strip.split("\n").first
  rescue StandardError
    nil
  end
end
