# Position and ETA messages arrive late, twice and out of order. Only the newest one moves a flight.
class FlightFeed
  STEP = 15.minutes
  SLIP = 70.minutes

  def initialize(workspace) = @workspace = workspace

  def ingest(flight, message_id:, reported_at:, eta:)
    outcome =
      if @workspace.position_reports.exists?(message_id: message_id, outcome: "applied")
        "duplicate"
      elsif flight.last_report_at && reported_at <= flight.last_report_at
        "out of date"
      else
        flight.update!(last_report_at: reported_at, eta: eta)
        "applied"
      end
    PositionReport.create!(workspace_id: @workspace.id, flight: flight, message_id: message_id,
                           reported_at: reported_at, eta: eta, outcome: outcome)
    outcome
  end

  # The simulated feed: on the second step it repeats a message and delivers an old one late.
  def advance
    @workspace.with_lock do
      @workspace.update!(clock: @workspace.clock + STEP, ticks: @workspace.ticks + 1)
      now = @workspace.clock
      airborne = @workspace.flights.select { |f| f.departs_at <= now && f.eta > now }
      airborne.each_with_index do |flight, index|
        eta = flight.eta
        eta += SLIP if @workspace.ticks == 1 && index.zero?
        id = "#{flight.id}-#{@workspace.ticks}"
        ingest(flight, message_id: id, reported_at: now, eta: eta)
        next unless @workspace.ticks == 2 && index.zero?

        ingest(flight, message_id: id, reported_at: now, eta: eta)
        ingest(flight, message_id: "#{flight.id}-late", reported_at: now - 25.minutes, eta: flight.arrives_at)
      end
    end
  end

  # A passenger leg is at risk when the aircraft cannot land and turn before it leaves.
  def self.conflicts(workspace)
    workspace.flights.group_by(&:aircraft_id).values.flat_map do |legs|
      # Empty legs are dropped when they get in the way, so they never put a passenger at risk.
      legs.reject { |f| f.kind == "empty" }.sort_by(&:departs_at).each_cons(2).filter_map do |first, second|
        next unless second.kind == "passenger" && first.eta > first.arrives_at

        short = ((first.eta + QuoteEngine::TURN - second.departs_at) / 60).ceil
        { flight_id: second.id, caused_by: first.id, minutes_short: short } if short.positive?
      end
    end
  end
end
