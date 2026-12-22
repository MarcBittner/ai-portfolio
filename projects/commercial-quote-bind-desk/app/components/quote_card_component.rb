class QuoteCardComponent < ViewComponent::Base
  def initialize(quote:, bindable: false)
    @quote = quote
    @bindable = bindable
  end

  def money(cents) = helpers.number_to_currency(cents / 100.0)
  def idempotency_key = "web-quote-#{@quote.id}"
end
