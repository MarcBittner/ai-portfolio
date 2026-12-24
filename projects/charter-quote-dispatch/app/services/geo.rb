module Geo
  EARTH_NM = 3440.065
  TAXI_HOURS = 0.2

  def self.distance(a, b)
    from = Catalog.airport(a)
    to = Catalog.airport(b)
    rad = Math::PI / 180
    dlat = (to.lat - from.lat) * rad
    dlon = (to.lon - from.lon) * rad
    h = Math.sin(dlat / 2)**2 + Math.cos(from.lat * rad) * Math.cos(to.lat * rad) * Math.sin(dlon / 2)**2
    2 * EARTH_NM * Math.asin(Math.sqrt(h))
  end

  def self.hours(a, b, knots) = a == b ? 0.0 : distance(a, b) / knots + TAXI_HOURS
end
