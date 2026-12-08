# Deterministic header-synonym matcher. It is the baseline the model has to beat and the
# fallback that fills any field the model leaves empty or gets wrong.
module MappingRules
  PATTERNS = {
    "commission" => /comm|provision|earning|payout/,
    "gross" => /gross|rev\b|revenue|price|preis|fare|total|amount|sales/,
    "currency" => /^cur|ccy|currency|waehrung/,
    "ref" => /conf|\bref|referenz|booking.?id|reservation|ticket|confirmation|^id$|\.id$/,
    "start_on" => /check.?in|depart|start|travel.?date|abreise|pick.?up|arriv|sail/,
    "traveler" => /guest|travel+er|passenger|pax|reisender|driver|^name$|guest_name/
  }.freeze
  ORDER = %w[commission currency start_on ref gross traveler].freeze

  def self.map(columns)
    used = {}
    ORDER.each do |field|
      col = columns.find { |c| !used.key?(c) && c.downcase.match?(PATTERNS[field]) }
      used[col] = field if col
    end
    used.invert
  end
end
