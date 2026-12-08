module Canonical
  FIELDS = %w[ref traveler start_on gross commission currency].freeze
  LABELS = {
    "ref" => "Booking reference", "traveler" => "Traveler", "start_on" => "Travel start date",
    "gross" => "Gross sale", "commission" => "Commission", "currency" => "Currency"
  }.freeze
  REQUIRED = %w[ref start_on gross commission currency].freeze
end
