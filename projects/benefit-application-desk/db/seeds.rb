return if Application.exists?

def seed_application(name, years_ago, extra = {})
  answers = {
    "full_name" => name, "date_of_birth" => "1988-04-12", "email" => "#{name.split.first.downcase}@example.com",
    "basis" => "general", "resident_since" => (Date.current << (years_ago * 12)).iso8601,
    "long_trip" => "no", "documents" => %w[green_card tax_transcripts]
  }.merge(extra)
  application = Application.create!(answers: answers)
  application.record!("applicant", "started")
  application.submit!
  application
end

seed_application("Amara Sample", 7)
seed_application("Teo Sample", 6, "long_trip" => "yes", "trip_explanation" => "Eight months abroad caring for a parent.",
                                  "documents" => %w[green_card tax_transcripts travel_record])
seed_application("Lin Sample", 4, "basis" => "spouse", "documents" => %w[green_card tax_transcripts marriage_certificate])
  .request_evidence!(document: "marriage_certificate", note: "The scan cut off the second page. Please send both pages.")

{ %w[residence resident_since] => 14, %w[documents documents] => 9, %w[about date_of_birth] => 4, %w[residence trip_explanation] => 3 }
  .each { |(step, field), n| n.times { FieldError.create!(step: step, field: field) } }
