# Simplified from INA 316(a) and 319(a): 5 years as a permanent resident, or 3 if married to a
# citizen, with filing allowed 90 days early.
class FilingRules
  STEPS = {
    "about" => %w[full_name date_of_birth email],
    "residence" => %w[basis resident_since long_trip trip_explanation],
    "documents" => %w[documents]
  }.freeze
  BASES = { "general" => 5, "spouse" => 3 }.freeze
  DOCUMENTS = {
    "green_card" => "Copy of your permanent resident card (both sides)",
    "tax_transcripts" => "Tax transcripts for the years you are counting",
    "marriage_certificate" => "Marriage certificate",
    "travel_record" => "Proof you kept your home in the United States during the trip"
  }.freeze

  def initialize(answers, today: Date.current)
    @answers = answers.to_h.stringify_keys
    @today = today
  end

  def errors(step = nil)
    names = step ? STEPS.fetch(step) : STEPS.values.flatten
    names.filter_map { |field| (message = check(field)) && { field: field, message: message } }
  end

  def required_documents
    list = %w[green_card tax_transcripts]
    list << "marriage_certificate" if value("basis") == "spouse"
    list << "travel_record" if value("long_trip") == "yes"
    list
  end

  def missing_documents = required_documents - Array(@answers["documents"])

  def earliest_filing_date
    since = date("resident_since")
    years = BASES[value("basis")]
    since && years ? since.advance(years: years) - 90 : nil
  end

  private

  def value(field) = @answers[field].to_s.strip

  def date(field)
    Date.iso8601(value(field)) if value(field).match?(/\A\d{4}-\d{2}-\d{2}\z/)
  rescue Date::Error
    nil
  end

  def check(field)
    case field
    when "full_name" then "Enter your full legal name." if value(field).empty?
    when "date_of_birth" then birth_date_error
    when "email" then "Enter an email address, like name@example.com." unless value(field).match?(/\A[^@\s]+@[^@\s]+\.[^@\s]+\z/)
    when "basis" then "Choose how you qualify." unless BASES.key?(value(field))
    when "resident_since" then residence_error
    when "long_trip" then "Answer yes or no." unless %w[yes no].include?(value(field))
    when "trip_explanation" then "Describe the trip: dates, and why you were away." if value("long_trip") == "yes" && value(field).empty?
    when "documents" then documents_error
    end
  end

  def birth_date_error
    born = date("date_of_birth")
    return "Enter your date of birth." unless born && born < @today

    "You must be 18 or older to file this application." if born.advance(years: 18) > @today
  end

  def residence_error
    since = date("resident_since")
    return "Enter the date you became a permanent resident." unless since && since <= @today

    earliest = earliest_filing_date
    "It is too early to file. You can file on or after #{earliest.strftime('%B %-d, %Y')}." if earliest && earliest > @today
  end

  def documents_error
    missing = missing_documents
    "Still needed: #{missing.map { |d| DOCUMENTS.fetch(d) }.join('; ')}." if missing.any?
  end
end
