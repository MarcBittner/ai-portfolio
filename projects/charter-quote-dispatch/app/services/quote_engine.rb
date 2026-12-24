# Every tail in the fleet, checked for seats, runway, range and schedule, then costed and priced.
class QuoteEngine
  TURN = 45.minutes
  MAX_FUEL_STOPS = 1
  BACKHAUL_NM = 120
  BACKHAUL_WINDOW = 8.hours

  def initialize(workspace, origin:, destination:, departs_at:, passengers:, ignore_flight: nil)
    @workspace = workspace
    @origin = origin
    @destination = destination
    @departs_at = departs_at
    @passengers = passengers
    @ignore = ignore_flight
  end

  def options
    @workspace.aircraft.includes(:flights).map { |a| option(a) }
              .sort_by { |o| [o[:available] ? 0 : 1, o[:price] || 0] }
  end

  def option(aircraft)
    spec = aircraft.spec
    base = { aircraft_id: aircraft.id, tail: aircraft.tail, category: spec[:label], seats: spec[:seats], available: false }
    return base.merge(reason: "Seats #{spec[:seats]}, trip needs #{@passengers}") if spec[:seats] < @passengers

    planner = RoutePlanner.new(spec)
    [@origin, @destination].each do |code|
      return base.merge(reason: "#{code} runway is too short for a #{spec[:label].downcase}") unless planner.usable?(code)
    end

    live = planner.legs(@origin, @destination)
    return base.merge(reason: "No chain of fuel stops reaches #{@destination}") unless live

    if live.size > MAX_FUEL_STOPS + 1
      return base.merge(reason: "Would need #{live.size - 1} fuel stops; #{MAX_FUEL_STOPS} is the most offered")
    end

    booked = aircraft.flights.select { |f| f.kind == "passenger" && f.id != @ignore }
    before = booked.select { |f| f.departs_at <= @departs_at }.last
    after = booked.find { |f| f.departs_at > @departs_at }
    position = before ? before.destination : aircraft.base

    ferry = planner.legs(position, @origin)
    return base.merge(reason: "Cannot position from #{position}") unless ferry

    ferry_starts = @departs_at - TURN - RoutePlanner.elapsed(ferry).hours
    ready = before ? [before.eta, before.arrives_at].max + TURN : @workspace.clock
    if ferry_starts < ready
      return base.merge(reason: before ? "Booked: still on #{before.origin} to #{before.destination}" : "Cannot be in #{@origin} in time")
    end

    arrives = @departs_at + RoutePlanner.elapsed(live).hours
    home = after ? after.origin : aircraft.base
    back = planner.legs(@destination, home)
    return base.merge(reason: "Cannot reach #{home} afterwards") unless back
    if after && arrives + TURN + RoutePlanner.elapsed(back).hours + TURN > after.departs_at
      return base.merge(reason: "Booked: #{after.origin} to #{after.destination} leaves too soon after")
    end

    backhaul = aircraft.flights.find do |f|
      f.kind == "empty" && (f.departs_at - @departs_at).abs <= BACKHAUL_WINDOW &&
        Geo.distance(f.origin, @origin) <= BACKHAUL_NM && Geo.distance(f.destination, @destination) <= BACKHAUL_NM
    end

    price = Pricing.new(spec, live: live, ferry: backhaul ? [] : ferry, back: backhaul ? [] : back,
                              departs_at: @departs_at, arrives_at: arrives, clock: @workspace.clock,
                              busy_share: busy_share, backhaul: backhaul.present?).call
    base.merge(
      available: true, position: position, home: home,
      live: live.map(&:to_h), ferry: ferry.map(&:to_h), back: back.map(&:to_h),
      fuel_stops: live.drop(1).map(&:from), departs_at: @departs_at, arrives_at: arrives,
      backhaul: backhaul.present?, lines: price[:lines], cost: price[:cost], floor: price[:floor], price: price[:price]
    )
  end

  private

  def busy_share
    @busy_share ||= begin
      day = @departs_at.all_day
      tails = @workspace.flights.where(kind: "passenger", departs_at: day).distinct.count(:aircraft_id)
      tails.fdiv([@workspace.aircraft.size, 1].max)
    end
  end
end
