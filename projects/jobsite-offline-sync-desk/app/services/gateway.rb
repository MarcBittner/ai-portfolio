require "net/http"
require "json"

# Client for the shared LLM gateway. Returns nil when no model answers, never raises.
module Gateway
  Reply = Struct.new(:text, :tier, keyword_init: true)

  def self.chat(system, prompt, visitor: "", max_tokens: 120)
    base = ENV["LLM_GATEWAY_URL"].to_s
    return nil if base.empty?

    uri = URI.join(base.chomp("/") + "/", "v1/chat/completions")
    req = Net::HTTP::Post.new(uri, "content-type" => "application/json", "x-visitor-id" => visitor.to_s)
    req.body = { messages: [{ role: "system", content: system }, { role: "user", content: prompt }],
                 max_tokens: max_tokens, temperature: 0 }.to_json
    res = Net::HTTP.start(uri.host, uri.port, use_ssl: uri.scheme == "https", open_timeout: 5, read_timeout: 20) { |h| h.request(req) }
    return reply_from(res.body) if res.is_a?(Net::HTTPSuccess)

    Rails.logger.warn("gateway answered HTTP #{res.code}")
    nil
  rescue StandardError => e
    Rails.logger.warn("gateway: #{e.class}: #{e.message}".first(200))
    nil
  end

  def self.reply_from(raw)
    body = JSON.parse(raw)
    # The gateway's "offline" tier is placeholder text, not a model's answer.
    return nil if body["x_tier"] == "offline"

    Reply.new(text: body.dig("choices", 0, "message", "content").to_s, tier: body["x_tier"].to_s)
  end
end
