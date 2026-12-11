require "json"
require "net/http"

module Llm
  SYSTEM = "You edit financial marketing so it follows a rule. Reply with only the new sentence. " \
           "Do not add any number that is not in the original.".freeze

  module_function

  def call(messages, visitor)
    uri = URI(ENV.fetch("LLM_GATEWAY_URL").chomp("/") + "/v1/chat/completions")
    req = Net::HTTP::Post.new(uri, "content-type" => "application/json", "x-visitor-id" => visitor)
    req.body = JSON.generate(messages: messages, max_tokens: 70, temperature: 0)
    res = Net::HTTP.start(uri.host, uri.port, use_ssl: uri.scheme == "https", read_timeout: 85, open_timeout: 10) { |h| h.request(req) }
    raise Net::HTTPError.new(res.code, res) unless res.is_a?(Net::HTTPSuccess)

    JSON.parse(res.body)
  end

  def judge(review, n, proposed)
    original = review.claims[n]["text"]
    problems = review.check_rewrite(n, proposed).map { |f| "still breaks #{f['section']} #{f['title']}" }
    fresh = proposed.scan(/\d+(?:\.\d+)?/).uniq - original.scan(/\d+(?:\.\d+)?/)
    problems << "invents a number: #{fresh.sort.join(', ')}" if fresh.any?
    problems
  end

  def propose(review, n, visitor = "")
    none = { available: false, text: "", problems: [] }
    return none.merge(note: "No model gateway is configured. Write the wording yourself.") if ENV["LLM_GATEWAY_URL"].to_s.empty?

    claim = review.claims[n]
    rules = claim["findings"].map { |f| f["text"] }.join(" ")
    messages = [{ role: "system", content: SYSTEM },
                { role: "user", content: "Rule: #{rules}\nSentence: #{claim['text']}\nNew sentence:" }]
    begin
      d = call(messages, visitor)
      text = d.dig("choices", 0, "message", "content").to_s.strip.split("\n").first.to_s.strip
    rescue Net::HTTPError => e
      why = e.message.start_with?("429") ? "Daily model limit reached" : "Model gateway error #{e.message[/\d+/]}"
      return none.merge(note: "#{why}. Write the wording yourself.")
    rescue StandardError => e
      return none.merge(note: "Model unreachable (#{e.class.name.split('::').last}). Write the wording yourself.")
    end
    text = text[1..-2] if text.length > 1 && text[0] == '"' && text[-1] == '"'
    note = "Answered by the #{d['x_tier'] || 'unknown'} tier"
    note += " (#{d['x_label']})" if d["x_label"]
    { available: true, text: text, problems: judge(review, n, text), note: note + "." }
  end
end
