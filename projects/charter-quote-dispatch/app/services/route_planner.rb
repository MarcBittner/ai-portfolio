# Fastest chain of legs between two airports for one aircraft category (Dijkstra over the airport list).
class RoutePlanner
  RESERVE = 0.9
  STOP_HOURS = 0.75

  Leg = Struct.new(:from, :to, :nm, :hours)

  def initialize(spec) = @spec = spec

  def usable?(code) = Catalog.airport(code).runway_ft >= @spec[:runway_ft]

  def reach_nm = @spec[:range_nm] * RESERVE

  def legs(from, to)
    return [] if from == to
    return nil unless usable?(from) && usable?(to)

    best = { from => 0.0 }
    previous = {}
    open = Catalog::AIRPORTS.keys.select { |code| usable?(code) }
    until open.empty?
      here = open.min_by { |code| best.fetch(code, Float::INFINITY) }
      break if here == to || !best.key?(here)

      open.delete(here)
      open.each do |nxt|
        next if Geo.distance(here, nxt) > reach_nm

        cost = best[here] + Geo.hours(here, nxt, @spec[:knots]) + (here == from ? 0 : STOP_HOURS)
        next unless cost < best.fetch(nxt, Float::INFINITY)

        best[nxt] = cost
        previous[nxt] = here
      end
    end
    return nil unless previous.key?(to)

    path = [to]
    path.unshift(previous[path.first]) until path.first == from
    path.each_cons(2).map { |a, b| Leg.new(a, b, Geo.distance(a, b).round, Geo.hours(a, b, @spec[:knots])) }
  end

  def self.elapsed(legs) = legs.sum(&:hours) + STOP_HOURS * [legs.size - 1, 0].max
end
