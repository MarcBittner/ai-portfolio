class AmountPickerComponent < ViewComponent::Base
  def initialize(amounts_cents:, selected_cents: amounts_cents[1])
    @amounts_cents = amounts_cents
    @selected_cents = selected_cents
  end
end
