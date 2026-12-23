RSpec.describe FilingRules do
  today = Date.new(2026, 6, 1)
  let(:answers) do
    { "full_name" => "Sam Sample", "date_of_birth" => "1990-01-01", "email" => "sam@example.com", "basis" => "general",
      "resident_since" => "2019-01-01", "long_trip" => "no", "documents" => %w[green_card tax_transcripts] }
  end

  def rules(changes = {}) = described_class.new(answers.merge(changes), today: Date.new(2026, 6, 1))

  it("accepts a complete application") { expect(rules.errors).to be_empty }

  it "allows filing 90 days before the five year mark, and not a day earlier" do
    since = (today + 90) << 60
    expect(rules("resident_since" => since.iso8601).errors("residence")).to be_empty
    expect(rules("resident_since" => (since + 1).iso8601).errors("residence").first[:message]).to include("on or after June 2, 2026")
  end

  it "uses three years and asks for a marriage certificate when filing through a spouse" do
    spouse = rules("basis" => "spouse", "resident_since" => "2022-01-01")
    expect(spouse.errors("residence")).to be_empty
    expect(spouse.missing_documents).to eq(["marriage_certificate"])
  end

  it "asks about a long trip and for proof of home" do
    traveller = rules("long_trip" => "yes")
    expect(traveller.errors.map { |e| e[:field] }).to eq(%w[trip_explanation documents])
  end

  it "rejects an applicant under 18 and a date that does not exist" do
    expect(rules("date_of_birth" => "2012-01-01").errors("about").first[:message]).to include("18 or older")
    expect(rules("date_of_birth" => "1990-02-30").errors("about").first[:field]).to eq("date_of_birth")
  end
end
