# The invented operator every visitor starts with, timed from the moment they arrive.
class SampleFleet
  FLEET = [%w[N101XD midsize KTEB], %w[N202XD light KPBI], %w[N303XD midsize KVNY],
           %w[N404XD heavy KHPN], %w[N505XD turboprop KDAL], %w[N606XD light KAPA]].freeze

  # tail, kind, from, to, departure in hours from the start of the visitor's clock
  SCHEDULE = [
    ["N101XD", "passenger", "KTEB", "KPBI", -0.75],
    ["N101XD", "passenger", "KPBI", "KTEB", 2.75],
    ["N303XD", "passenger", "KVNY", "KLAS", -0.25],
    ["N303XD", "empty", "KLAS", "KVNY", 27.0],
    ["N404XD", "passenger", "KHPN", "KBFI", 1.5],
    ["N505XD", "passenger", "KDAL", "KHOU", 3.0],
    ["N606XD", "passenger", "KAPA", "KASE", 5.0],
    ["N202XD", "passenger", "KPBI", "KATL", 20.0]
  ].freeze

  def self.create!(token, now: Time.current)
    clock = now.utc.change(sec: 0)
    clock -= (clock.min % 15).minutes
    Workspace.transaction do
      workspace = Workspace.create!(token: token, clock: clock)
      tails = FLEET.to_h { |tail, category, base| [tail, workspace.aircraft.create!(tail: tail, category: category, base: base)] }
      SCHEDULE.each do |tail, kind, from, to, offset|
        aircraft = tails.fetch(tail)
        departs = clock + offset.hours
        arrives = departs + Geo.hours(from, to, aircraft.spec[:knots]).hours
        workspace.flights.create!(aircraft: aircraft, kind: kind, origin: from, destination: to,
                                  departs_at: departs, arrives_at: arrives, eta: arrives)
      end
      workspace
    end
  end
end
