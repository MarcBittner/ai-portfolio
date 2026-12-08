require "json"

# The model proposes; this checks the proposal against what the scanner and the manifest rules know.
module Review
  Result = Struct.new(:kind, :risks, :refactor, :reply, :rejected, keyword_init: true)

  SYSTEM = "You review Ruby code being moved from a single server to Kubernetes. " \
           "Reply with JSON only: {\"kind\":\"Deployment\" or \"CronJob\",\"risks\":[{\"line\":number,\"why\":\"under 15 words\"}] (at most 3)," \
           "\"refactor\":\"one sentence, under 30 words\"}"

  def self.prompt(source, runs_today)
    numbered = source.lines.first(40).map.with_index(1) { |l, i| "#{i}: #{l.rstrip}" }.join("\n")
    "Runs today as: #{runs_today}\n#{numbered}"
  end

  def self.call(source, runs_today:, shape: nil, visitor: "")
    reply = Gateway.chat(SYSTEM, prompt(source, runs_today), visitor:, max_tokens: 220)
    expected = ManifestBuilder.kind_for(source, shape)
    return Result.new(risks: [], reply: nil, rejected: "No model answered. Scanner findings and the manifest below do not depend on one.") unless reply

    check(reply, source, expected)
  end

  def self.check(reply, source, expected)
    data = JSON.parse(reply.text[/\{.*\}/m].to_s)
    flagged = HazardScanner.scan(source).map(&:line)
    last = source.lines.size
    risks = Array(data["risks"]).first(3).filter_map do |r|
      line = r.is_a?(Hash) && Integer(r["line"].to_s, exception: false)
      next unless line

      status = if line < 1 || line > last then "rejected: no such line"
               elsif flagged.include?(line) then "agrees with scanner"
               else "model only, unverified"
               end
      { line:, why: r["why"].to_s.first(160), status: }
    end
    kind = data["kind"].to_s
    rejected = "The model proposed #{kind.presence || 'no kind'}; the schedule and shape rules require #{expected}. The rules win." if kind != expected
    Result.new(kind:, risks:, refactor: data["refactor"].to_s.first(300), reply:, rejected:)
  rescue JSON::ParserError, TypeError
    Result.new(risks: [], reply:, rejected: "The model's reply was not valid JSON, so none of it is used.")
  end
end
