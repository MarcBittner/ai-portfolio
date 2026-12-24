class DeskController < ApplicationController
  MAX_QUOTES = 40

  def state = render(json: snapshot)

  def quote
    request = trip_request
    return render(json: { error: request }, status: :unprocessable_entity) if request.is_a?(String)

    options = QuoteEngine.new(workspace, **request).options
    saved = options.select { |o| o[:available] }.map do |option|
      workspace.quotes.create!(aircraft_id: option[:aircraft_id], origin: request[:origin],
                               destination: request[:destination], departs_at: request[:departs_at],
                               passengers: request[:passengers], price: option[:price], plan: option)
    end
    ids = saved.to_h { |q| [q.aircraft_id, q.id] }
    Quote.where(id: workspace.quotes.where(status: "open").offset(MAX_QUOTES).map(&:id)).delete_all
    render json: { options: options.map { |o| o.merge(quote_id: ids[o[:aircraft_id]]) } }
  end

  def book
    Booking.new(workspace.quotes.find(params[:id])).call
    render json: snapshot
  rescue Booking::Refused => e
    render json: { error: e.message }, status: :conflict
  end

  def advance
    return render(json: { error: "The sample day is over. Press Reset." }, status: :conflict) if workspace.ticks >= 96

    FlightFeed.new(workspace).advance
    render json: snapshot
  end

  # Moves an at-risk passenger leg to another tail, or previews the tails that could take it.
  def reassign
    flight = workspace.flights.find(params[:id])
    return render(json: { error: "Only a passenger leg that has not left can move" }, status: :conflict) unless movable?(flight)

    engine = QuoteEngine.new(workspace, origin: flight.origin, destination: flight.destination,
                                        departs_at: flight.departs_at, passengers: 1, ignore_flight: flight.id)
    candidates = engine.options.select { |o| o[:available] && o[:aircraft_id] != flight.aircraft_id && o[:fuel_stops].empty? }
    return render(json: { candidates: candidates }) if params[:aircraft_id].blank?

    chosen = candidates.find { |o| o[:aircraft_id] == params[:aircraft_id].to_i }
    return render(json: { error: "That tail cannot cover this leg" }, status: :conflict) unless chosen

    knots = workspace.aircraft.find(chosen[:aircraft_id]).spec[:knots]
    arrives = flight.departs_at + Geo.hours(flight.origin, flight.destination, knots).hours
    Flight.transaction do
      flight.update!(aircraft_id: chosen[:aircraft_id], arrives_at: arrives, eta: arrives)
      flight.quote&.update!(aircraft_id: chosen[:aircraft_id])
      add_positioning(flight, chosen[:ferry])
    end
    render json: snapshot
  rescue ActiveRecord::StatementInvalid => e
    raise unless e.cause.is_a?(PG::ExclusionViolation)

    render json: { error: "The database refused a double booking on that tail" }, status: :conflict
  end

  def reset
    Workspace.where(id: workspace.id).delete_all
    @workspace = start_workspace
    render json: snapshot
  end

  private

  def add_positioning(flight, legs)
    finish = flight.departs_at - QuoteEngine::TURN
    legs.reverse_each do |leg|
      start = finish - leg[:hours].hours
      workspace.flights.create!(aircraft_id: flight.aircraft_id, kind: "ferry", origin: leg[:from],
                                destination: leg[:to], departs_at: start, arrives_at: finish, eta: finish)
      finish = start - RoutePlanner::STOP_HOURS.hours
    end
  end

  def movable?(flight) = flight.kind == "passenger" && flight.departs_at > workspace.clock

  def trip_request
    origin = params[:origin].to_s
    destination = params[:destination].to_s
    return "Choose two different airports" unless Catalog::AIRPORTS.key?(origin) && Catalog::AIRPORTS.key?(destination) && origin != destination

    departs = Time.iso8601(params[:departs_at].to_s).utc
    return "Departure must be in the next 60 days" unless departs > workspace.clock && departs < workspace.clock + 60.days

    passengers = Integer(params[:passengers].to_s, 10)
    return "Passengers must be 1 to 14" unless passengers.between?(1, 14)

    { origin: origin, destination: destination, departs_at: departs, passengers: passengers }
  rescue ArgumentError
    "Enter a departure time and a passenger count"
  end

  def snapshot
    current = Workspace.find(workspace.id)
    workspace.touch
    {
      clock: current.clock,
      airports: Catalog::AIRPORTS.values.map(&:to_h),
      aircraft: current.aircraft.map { |a| { id: a.id, tail: a.tail, base: a.base, category: a.spec[:label], seats: a.spec[:seats], range_nm: a.spec[:range_nm] } },
      flights: current.flights.map { |f| f.attributes.slice("id", "aircraft_id", "kind", "origin", "destination", "departs_at", "arrives_at", "eta", "quote_id") },
      conflicts: FlightFeed.conflicts(current),
      reports: current.position_reports.limit(8).includes(:flight).map { |r| { id: r.id, route: "#{r.flight.origin} to #{r.flight.destination}", reported_at: r.reported_at, eta: r.eta, outcome: r.outcome } },
      booked: current.quotes.where(status: "booked").map { |q| { id: q.id, origin: q.origin, destination: q.destination, departs_at: q.departs_at, price: q.price, aircraft_id: q.aircraft_id } }
    }
  end
end
