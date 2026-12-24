require "net/http"

module Llm
  class Unavailable < StandardError; end
  Reply = Struct.new(:text, :source)
  MAX_PER_DESK = 30

  class << self
    attr_writer :client

    def chat(desk, system, prompt, max_tokens:)
      raise Unavailable, "model budget for this session is used up" if desk.model_calls >= MAX_PER_DESK
      desk.increment!(:model_calls)
      (@client || method(:gateway)).call(system, prompt, max_tokens)
    end

    private

    def gateway(system, prompt, max_tokens)
      url = ENV["LLM_GATEWAY_URL"].to_s.chomp("/")
      raise Unavailable, "no model configured" if url.empty?
      uri = URI("#{url}/v1/chat/completions")
      body = { messages: [{ role: "system", content: system }, { role: "user", content: prompt }], max_tokens:, temperature: 0 }
      res = Net::HTTP.start(uri.host, uri.port, use_ssl: uri.scheme == "https", open_timeout: 5, read_timeout: 25) do |http|
        http.post(uri.path, body.to_json, "content-type" => "application/json")
      end
      raise Unavailable, "HTTP #{res.code}" unless res.is_a?(Net::HTTPSuccess)
      data = JSON.parse(res.body)
      raise Unavailable, "model is offline" if data["x_tier"] == "offline"
      text = data.dig("choices", 0, "message", "content") or raise Unavailable, "malformed reply"
      Reply.new(text, [data["model"], data["x_tier"] == "fallback" ? "small fallback model" : data["x_tier"]].compact.join(", "))
    rescue Timeout::Error, SystemCallError, SocketError, OpenSSL::SSL::SSLError, JSON::ParserError => e
      raise Unavailable, e.class.name
    end
  end
end
