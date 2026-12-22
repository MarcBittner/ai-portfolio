require "net/http"
require "json"

# A model words the note to the author. It never decides the verdict, and its text must pass the checks below.
class ReviewNote
  SYSTEM = "You review changes to marina booking payment code. In at most 3 short sentences, tell the author what " \
           "the replay found and what to do next. Use only the facts given. Do not add numbers. Plain text."

  def initialize(change, result, gateway: ENV["LLM_GATEWAY_URL"].to_s)
    @change = change
    @result = result.deep_symbolize_keys
    @gateway = gateway
  end

  def call
    draft = ask
    return { text: template, source: "template", note: "No model answered, so this is the built-in wording." } unless draft

    why = problem(draft)
    return { text: template, source: "template", note: "The model's draft was rejected because #{why}." } if why

    { text: draft.strip, source: "model", note: "Written by a language model and checked against the replay." }
  end

  def facts
    regions = @result[:examples].reject { |e| e[:allowed] }.map { |e| e[:region] }.uniq
    ["Change: #{@change.title}", "Allowed to touch: #{@change.scope}",
     "Verdict: #{@result[:passed] ? 'passed' : 'blocked'}",
     "Bookings replayed: #{@result[:replayed]}", "Changed as declared: #{@result[:expected]}",
     "Changed outside the declaration: #{@result[:unexpected]}", "Books that do not balance: #{@result[:unbalanced]}",
     ("Regions touched outside the declaration: #{regions.join(', ')}" if regions.any?)].compact.join("\n")
  end

  def problem(text)
    return "it was empty" if text.strip.empty?

    invented = text.delete(",").scan(/\d+/) - facts.delete(",").scan(/\d+/)
    return "it stated a number the replay did not measure (#{invented.first})" if invented.any?
    if !@result[:passed] && text.match?(/\b(safe to (ship|merge|release)|looks good|lgtm|ready to ship)\b/i)
      return "it called a blocked change safe"
    end

    nil
  end

  def template
    r = @result
    return "Passed. #{r[:expected]} of #{r[:replayed]} past bookings change, all inside what you declared." if r[:passed]

    parts = []
    parts << "#{r[:unexpected]} bookings change outside what you declared (#{@change.scope})" if r[:unexpected].positive?
    parts << "#{r[:unbalanced]} bookings no longer balance" if r[:unbalanced].positive?
    "Blocked: #{parts.join(', and ')}. Open the listed bookings, fix the code, and replay."
  end

  private

  def ask
    return nil if @gateway.empty?

    uri = URI.join(@gateway.chomp("/") + "/", "v1/chat/completions")
    body = { messages: [{ role: "system", content: SYSTEM }, { role: "user", content: facts }], max_tokens: 160 }
    res = Net::HTTP.start(uri.host, uri.port, use_ssl: uri.scheme == "https", open_timeout: 5, read_timeout: 20) do |http|
      http.post(uri.path, JSON.generate(body), "content-type" => "application/json")
    end
    return nil unless res.is_a?(Net::HTTPSuccess)

    data = JSON.parse(res.body)
    # The gateway's "offline" tier is placeholder text, not a model's answer.
    data["x_tier"] == "offline" ? nil : data.dig("choices", 0, "message", "content").presence
  rescue StandardError => e
    Rails.logger.warn("gateway: #{e.class}")
    nil
  end
end
