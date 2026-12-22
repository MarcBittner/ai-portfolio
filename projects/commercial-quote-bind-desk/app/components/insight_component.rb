class InsightComponent < ViewComponent::Base
  def initialize(insight)
    @insight = insight
  end

  def grounded? = !!Catalog.passage(@insight.guidance_id)&.fetch("text")&.include?(@insight.guidance_quote.to_s)

  def title = Catalog.label(@insight.class_code) || "Unknown class: #{@insight.class_code.presence || 'none'}"
end
