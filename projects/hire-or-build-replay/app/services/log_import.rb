require "csv"

# Reads a visitor's case log. Every refusal names the row and the column.
class LogImport
  MAX_BYTES = 1_000_000
  MAX_ROWS = 10_000
  MAX_WEEKS = 60
  BASE = %w[week kind minutes].freeze

  def self.columns(ask) = BASE + ["message", *ask.tool::FACTS.keys, "outcome"]

  def self.export(ask)
    CSV.generate do |csv|
      csv << columns(ask)
      WorkItem.where(team: ask.id).order(:id).each do |item|
        csv << [item.week, item.kind, item.minutes, item.message, *ask.tool::FACTS.keys.map { item.facts&.fetch(_1) }, item.outcome]
      end
    end
  end

  def initialize(ask, text)
    @ask = ask
    @text = text
  end

  def rows
    raise InvalidInput, "The log is larger than 1 MB. Send fewer weeks." if @text.bytesize > MAX_BYTES

    text = @text.dup.force_encoding("UTF-8").delete_prefix("\uFEFF")
    raise InvalidInput, "The log is not UTF-8 text." unless text.valid_encoding?

    # Row by row: a whole table in memory would not fit next to a second visitor.
    parsed = []
    CSV.new(text, headers: true, skip_blanks: true, header_converters: ->(h) { h.to_s.strip.downcase }).each do |row|
      check_columns(row.headers) if parsed.empty?
      raise InvalidInput, "The log has more than #{MAX_ROWS.to_fs(:delimited)} rows. Send fewer weeks." if parsed.size == MAX_ROWS

      parsed << read(row, parsed.size + 2)
    end
    raise InvalidInput, "The log is empty. The first line needs the column names, then one line per case." if parsed.empty?

    check_content(parsed)
    parsed
  rescue CSV::MalformedCSVError => e
    raise InvalidInput, "The log is not valid CSV: #{e.message.truncate(120)}"
  end

  private

  def check_columns(headers)
    missing = self.class.columns(@ask) - headers.compact
    raise InvalidInput, "Missing columns: #{missing.join(', ')}." if missing.any?
  end

  def check_content(rows)
    raise InvalidInput, "The log covers more than #{MAX_WEEKS} weeks. Send fewer." if rows.map { _1[:week] }.uniq.size > MAX_WEEKS
    return if rows.any? { _1[:kind] == @ask.tool::KIND }

    raise InvalidInput, "No row has the kind \"#{@ask.tool::KIND}\". That is the work this tool can replay."
  end

  def read(row, line)
    kind = row["kind"].to_s.strip
    raise InvalidInput, "Row #{line}: kind is empty." if kind.empty?

    item = { team: @ask.id, week: whole(row, "week", line, 1, 9_999), kind: kind.truncate(60),
             minutes: whole(row, "minutes", line, 0, 1_440), message: nil, facts: nil, outcome: nil }
    return item unless kind.casecmp?(@ask.tool::KIND)

    outcome = row["outcome"].to_s.strip.downcase
    unless @ask.tool::OUTCOMES.include?(outcome)
      raise InvalidInput, "Row #{line}: outcome must be one of #{@ask.tool::OUTCOMES.join(', ')}."
    end

    item.merge(kind: @ask.tool::KIND, message: row["message"].to_s.truncate(1_000), outcome:,
               facts: Facts.parse(@ask, row, "Row #{line}: "))
  end

  def whole(row, column, line, low, high)
    value = Integer(row[column].to_s.strip, 10, exception: false)
    return value if value&.between?(low, high)

    raise InvalidInput, "Row #{line}: #{column} must be a whole number from #{low} to #{high.to_fs(:delimited)}."
  end
end
