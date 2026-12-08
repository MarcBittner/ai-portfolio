require "json"

class MappingProposer
  SYSTEM = "You map supplier feed columns to a fixed schema. Reply with ONE JSON object only, " \
           "with exactly these keys: ref, traveler, start_on, gross, commission, currency. " \
           "Each value is a column name copied exactly from the column list, or null."

  Outcome = Struct.new(:mapping, :sources, :tier, :label, :note, keyword_init: true)

  def self.call(sample, visitor: "")
    rows = FeedSample.rows(sample)
    columns = FeedSample.columns(sample)
    fallback = MappingRules.map(columns)
    reply = Gateway.chat(SYSTEM, prompt(columns, rows.first), visitor: visitor)
    proposal, parse_note = parse(reply&.text)
    result = MappingValidator.call(proposal, columns, fallback)

    notes = []
    notes << "No model answered; every field comes from the header rules." if reply.nil?
    notes << parse_note if reply && parse_note
    notes.concat(result.rejected.map { |r| "Rejected model output, #{r}." })
    Outcome.new(mapping: result.mapping, sources: result.sources,
                tier: reply ? reply.tier : "rules", label: reply ? reply.label : "No model configured or reachable: header rules only.",
                note: notes.join(" "))
  end

  def self.prompt(columns, first_row)
    "Columns: #{columns.to_json}\nFirst row: #{first_row.to_json}"
  end

  def self.parse(text)
    return [nil, nil] if text.nil?

    json = text[/\{.*\}/m]
    return [nil, "The model's answer contained no JSON object."] unless json

    [JSON.parse(json), nil]
  rescue JSON::ParserError
    [nil, "The model's answer was not valid JSON."]
  end
end
