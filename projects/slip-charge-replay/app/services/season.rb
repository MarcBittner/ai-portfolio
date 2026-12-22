# Invented marinas and one season of bookings, the same on every start.
class Season
  MARINAS = [
    ["Cormorant Cove Marina", "Florida", "United States", "USD", 350, 700],
    ["Tern Point Yacht Basin", "Florida", "United States", "USD", 425, 750],
    ["Gull Rock Harbor", "Maine", "United States", "USD", 300, 550],
    ["Heron Bay Docks", "Maryland", "United States", "USD", 275, 600],
    ["Spruce Inlet Marina", "Nova Scotia", "Canada", "CAD", 325, 1400],
    ["Port des Mouettes", "Provence", "France", "EUR", 310, 2000]
  ].freeze

  def self.load!(count: 2400)
    rng = Random.new(20)
    marinas = MARINAS.map do |name, region, country, currency, rate, tax|
      Marina.create!(name: name, region: region, country: country, currency: currency,
                     rate_per_foot_night: rate, tax_bps: tax)
    end
    rows = (1..count).map do |i|
      marina = marinas.sample(random: rng)
      nights = rng.rand < 0.08 ? rng.rand(28..60) : rng.rand(1..9)
      length = rng.rand(22..64)
      { marina_id: marina.id, reference: format("SL-%05d", i), arrives_on: Date.new(2026, 4, 1) + rng.rand(200),
        nights: nights, length_ft: length }.merge(Charge.call(marina, nights: nights, length_ft: length))
    end
    Reservation.insert_all!(rows)
  end
end
