# What a model (or the built-in reader) claims about a business, and what the checks made of it.
Insight = Data.define(:class_code, :evidence, :guidance_id, :guidance_quote, :source, :status, :problems) do
  def initialize(class_code:, guidance_id:, guidance_quote:, source:, evidence: [], status: "unchecked", problems: [])
    super
  end

  def verified? = status == "verified"
  def rejected? = status == "rejected"
end
