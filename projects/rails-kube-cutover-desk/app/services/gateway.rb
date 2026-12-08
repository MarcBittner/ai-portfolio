require "net/http"
require "json"

# Client for the shared LLM gateway. Returns nil when no model answers, never raises.
module Gateway
  Reply = Struct.new(:text, :tier, :label, keyword_init: true)

  def self.configured? = ENV["LLM_GATEWAY_URL"].to_s != ""

  def self.chat(system, prompt, visitor: "", max_tokens: 160)
    return nil unless configured?

    uri = URI.join(ENV["LLM_GATEWAY_URL"].chomp("/") + "/", "v1/chat/completions")
    2.times do |attempt|
      res = post(uri, request_body(system, prompt, max_tokens), visitor)
      return reply_from(res) if res.is_a?(Net::HTTPSuccess)

      OpsEvent.record("gateway_error", "gateway answered HTTP #{res.code} (attempt #{attempt + 1})")
      break unless res.code == "429" && attempt.zero?

      sleep [res["retry-after"].to_i, 15].min
    end
    nil
  rescue StandardError => e
    OpsEvent.record("gateway_error", "#{e.class}: #{e.message}".first(200))
    nil
  end

  def self.request_body(system, prompt, max_tokens)
    { messages: [{ role: "system", content: system }, { role: "user", content: prompt }], max_tokens: max_tokens }
  end

  def self.post(uri, body, visitor)
    req = Net::HTTP::Post.new(uri, "content-type" => "application/json", "x-visitor-id" => visitor.to_s)
    req.body = body.to_json
    Net::HTTP.start(uri.host, uri.port, use_ssl: uri.scheme == "https", open_timeout: 5, read_timeout: 70) { |h| h.request(req) }
  end

  def self.reply_from(res)
    body = JSON.parse(res.body)
    # The gateway's "offline" tier is placeholder text, not a model's answer.
    return nil if body["x_tier"] == "offline"

    Reply.new(text: body.dig("choices", 0, "message", "content").to_s, tier: body["x_tier"].to_s, label: body["x_label"].to_s)
  end
end
