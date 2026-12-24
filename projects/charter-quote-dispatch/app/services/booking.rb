class Booking
  Refused = Class.new(StandardError)

  def initialize(quote) = @quote = quote

  def call
    workspace = @quote.workspace
    workspace.with_lock do
      @quote.reload
      raise Refused, "This quote is already booked" unless @quote.status == "open"

      aircraft = @quote.aircraft
      option = QuoteEngine.new(workspace, origin: @quote.origin, destination: @quote.destination,
                                          departs_at: @quote.departs_at, passengers: @quote.passengers).option(aircraft)
      raise Refused, "#{aircraft.tail} can no longer fly this trip. #{option[:reason]}" unless option[:available]

      write_legs(aircraft, option)
      @quote.update!(status: "booked")
    end
  rescue ActiveRecord::StatementInvalid => e
    raise Refused, "The database refused a double booking on this tail" if e.cause.is_a?(PG::ExclusionViolation)

    raise
  end

  private

  def write_legs(aircraft, option)
    ferry_hours = option[:ferry].sum { |l| l[:hours] } + RoutePlanner::STOP_HOURS * [option[:ferry].size - 1, 0].max
    live_start = @quote.departs_at
    live_end = option[:arrives_at]
    ferry_start = live_start - QuoteEngine::TURN - ferry_hours.hours
    # Empty legs are plans, not commitments: the new trip replaces the ones it overlaps.
    aircraft.flights.where(kind: "empty").where("departs_at < ? AND arrives_at > ?", live_end + 12.hours, ferry_start - 2.hours).delete_all
    add(aircraft, "ferry", option[:ferry], ferry_start)
    add(aircraft, "passenger", option[:live], live_start)
    add(aircraft, "empty", option[:back], live_end + QuoteEngine::TURN)
  end

  def add(aircraft, kind, legs, start)
    legs.each do |leg|
      finish = start + leg[:hours].hours
      @quote.workspace.flights.create!(aircraft: aircraft, quote: @quote, kind: kind, origin: leg[:from],
                                       destination: leg[:to], departs_at: start, arrives_at: finish, eta: finish)
      start = finish + RoutePlanner::STOP_HOURS.hours
    end
  end
end
