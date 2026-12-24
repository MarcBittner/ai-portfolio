require_relative "test_helper"

class DeskTest < ActiveSupport::TestCase
  test "a trip longer than the range gets a fuel stop, and no leg exceeds range with reserve" do
    spec = Catalog::CATEGORIES.fetch("light")
    legs = RoutePlanner.new(spec).legs("KTEB", "KVNY")
    assert_operator legs.size, :>=, 2
    assert legs.all? { |l| l.nm <= spec[:range_nm] * RoutePlanner::RESERVE + 1 }
    assert_equal "KTEB", legs.first.from
    assert_equal "KVNY", legs.last.to
  end

  test "a routing that needs two fuel stops is not offered" do
    option = engine(fleet, "KTEB", "KVNY", 80).options.find { |o| o[:tail] == "N505XD" }
    refute option[:available]
    assert_match "fuel stops", option[:reason]
  end

  test "a short runway rules a heavy jet out" do
    option = engine(fleet, "KSQL", "KLAS", 80).options.find { |o| o[:tail] == "N404XD" }
    refute option[:available]
    assert_match "runway", option[:reason]
  end

  test "every price is at or above its floor and equals the sum of its lines" do
    engine(fleet, "KTEB", "KPBI", 80).options.select { |o| o[:available] }.each do |o|
      assert_operator o[:price], :>=, o[:floor]
      assert_equal o[:price], o[:lines].sum { |l| l[:amount] }
    end
  end

  test "filling a scheduled empty leg is priced without positioning" do
    option = engine(fleet, "KLAS", "KVNY", 27).options.find { |o| o[:tail] == "N303XD" }
    assert option[:backhaul]
    assert option[:lines].any? { |l| l[:label] == "Empty leg match" }
    refute option[:lines].any? { |l| l[:label].start_with?("Positioning") }
  end

  test "booking the same tail twice for the same hours is refused" do
    workspace = fleet
    args = { origin: "KTEB", destination: "KPBI", departs_at: NOW + 50.hours, passengers: 4 }
    option = QuoteEngine.new(workspace, **args).options.find { |o| o[:available] }
    first = save_quote(workspace, option, args)
    second = save_quote(workspace, option, args)
    Booking.new(first).call
    assert_raises(Booking::Refused) { Booking.new(second).call }
    assert_equal 1, workspace.flights.where(quote_id: first.id, kind: "passenger").count
  end

  test "the database itself refuses overlapping passenger legs" do
    workspace = fleet
    leg = workspace.flights.where(kind: "passenger").first
    assert_raises(ActiveRecord::StatementInvalid) do
      workspace.flights.create!(leg.attributes.except("id"))
    end
  end

  test "a delay puts the next leg at risk, and duplicate or old messages change nothing" do
    workspace = fleet
    feed = FlightFeed.new(workspace)
    assert_empty FlightFeed.conflicts(workspace)
    feed.advance
    risk = FlightFeed.conflicts(Workspace.find(workspace.id)).first
    assert_equal tail(workspace, "N101XD").id, Flight.find(risk[:flight_id]).aircraft_id
    eta = Flight.find(risk[:caused_by]).eta
    feed.advance
    assert_equal eta, Flight.find(risk[:caused_by]).eta
    assert_equal ["duplicate", "out of date"], workspace.position_reports.where.not(outcome: "applied").map(&:outcome).sort
  end
end
