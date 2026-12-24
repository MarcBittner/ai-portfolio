module Catalog
  Airport = Struct.new(:code, :city, :lat, :lon, :runway_ft, :landing_fee)

  AIRPORTS = [
    ["KTEB", "Teterboro", 40.850, -74.061, 7000, 900], ["KHPN", "White Plains", 41.067, -73.708, 6549, 700],
    ["KBED", "Bedford", 42.470, -71.289, 7011, 500], ["KIAD", "Washington Dulles", 38.944, -77.456, 11500, 800],
    ["KPBI", "West Palm Beach", 26.683, -80.096, 10001, 600], ["KOPF", "Opa-locka", 25.907, -80.278, 8002, 500],
    ["KATL", "Atlanta", 33.637, -84.428, 12390, 700], ["KBNA", "Nashville", 36.124, -86.678, 11030, 400],
    ["KPWK", "Chicago Executive", 42.114, -87.901, 5001, 400], ["KSTL", "St. Louis", 38.749, -90.370, 11019, 350],
    ["KMCI", "Kansas City", 39.298, -94.714, 10801, 300], ["KICT", "Wichita", 37.650, -97.433, 10301, 250],
    ["KOMA", "Omaha", 41.303, -95.894, 9502, 250], ["KDAL", "Dallas Love", 32.847, -96.852, 8800, 500],
    ["KHOU", "Houston Hobby", 29.645, -95.279, 7602, 450], ["KAPA", "Denver Centennial", 39.570, -104.849, 10000, 450],
    ["KASE", "Aspen", 39.223, -106.869, 8006, 1100], ["KSLC", "Salt Lake City", 40.788, -111.978, 12000, 400],
    ["KSDL", "Scottsdale", 33.623, -111.911, 8249, 500], ["KLAS", "Las Vegas", 36.080, -115.152, 14515, 600],
    ["KVNY", "Van Nuys", 34.210, -118.490, 8001, 800], ["KSQL", "San Carlos", 37.512, -122.249, 2600, 200],
    ["KSJC", "San Jose", 37.362, -121.929, 11000, 700], ["KBFI", "Seattle Boeing Field", 47.530, -122.302, 10007, 400]
  ].to_h { |row| [row[0], Airport.new(*row)] }.freeze

  # Illustrative performance and rates, not any manufacturer's figures.
  CATEGORIES = {
    "turboprop" => { label: "Turboprop", seats: 8, range_nm: 1100, knots: 290, hourly: 2100, runway_ft: 3000 },
    "light" => { label: "Light jet", seats: 7, range_nm: 1500, knots: 410, hourly: 3200, runway_ft: 4500 },
    "midsize" => { label: "Midsize jet", seats: 8, range_nm: 2400, knots: 430, hourly: 4300, runway_ft: 5000 },
    "heavy" => { label: "Heavy jet", seats: 14, range_nm: 4000, knots: 460, hourly: 7200, runway_ft: 6000 }
  }.freeze

  def self.airport(code) = AIRPORTS.fetch(code.to_s)
end
