# Each sample pull request. The code strings below are what the page shows AND what the gate runs.
# They are fixed in the repository; the web app never evaluates anything a visitor types.
module Changes
  Change = Struct.new(:id, :number, :title, :endpoint, :story, :base, :head, :fix, :fix_migration, :fix_note,
                      :expect, keyword_init: true)

  ALL = [
    Change.new(
      id: "last-service", number: 412, title: "Show the last service date on the vehicle list",
      endpoint: "GET /vehicles", expect: "queries",
      story: "Reads fine in review and is fast with five vehicles on a laptop. It runs one more query per vehicle.",
      base: <<~RUBY,
        Vehicle.where(account_id: 7).order(:id).limit(50).map do |v|
          [v.name]
        end
      RUBY
      head: <<~RUBY,
        Vehicle.where(account_id: 7).order(:id).limit(50).map do |v|
          last = v.service_entries.order(completed_at: :desc).first
          [v.name, last&.completed_at&.to_date.to_s]
        end
      RUBY
      fix: <<~RUBY,
        vehicles = Vehicle.where(account_id: 7).order(:id).limit(50).to_a
        last = ServiceEntry.where(vehicle_id: vehicles.map(&:id))
                           .group(:vehicle_id).maximum(:completed_at)
        vehicles.map { |v| [v.name, last[v.id]&.to_date.to_s] }
      RUBY
      fix_note: "Load the dates for all fifty vehicles in one grouped query."
    ),
    Change.new(
      id: "fuel-vendor", number: 418, title: "Filter the fuel log by station",
      endpoint: "GET /fuel_entries?vendor=", expect: "seq_scan",
      story: "A new filter on a column with no index. Every request reads the whole fuel table.",
      base: <<~RUBY,
        FuelEntry.where(vehicle_id: 1200)
                 .order(fueled_at: :desc).limit(25).pluck(:id)
      RUBY
      head: <<~RUBY,
        FuelEntry.where(vendor_name: "Station 17")
                 .order(fueled_at: :desc).limit(25).pluck(:id)
      RUBY
      fix: <<~RUBY,
        FuelEntry.where(vendor_name: "Station 17")
                 .order(fueled_at: :desc).limit(25).pluck(:id)
      RUBY
      fix_migration: "CREATE INDEX index_fuel_entries_on_vendor_and_fueled_at ON fuel_entries (vendor_name, fueled_at)",
      fix_note: "Same code, plus a migration adding an index on (vendor_name, fueled_at). In production: add_index ..., algorithm: :concurrently."
    ),
    Change.new(
      id: "daily-cost", number: 423, title: "Daily service cost on the dashboard",
      endpoint: "GET /dashboard", expect: "seq_scan",
      story: "The column is indexed, but wrapping it in date() hides it from the index.",
      base: <<~RUBY,
        ServiceEntry.where(vehicle_id: 42).sum(:total_cents)
      RUBY
      head: <<~RUBY,
        ServiceEntry.where("date(completed_at) = ?", "2026-03-14")
                    .sum(:total_cents)
      RUBY
      fix: <<~RUBY,
        ServiceEntry.where(completed_at: Time.utc(2026, 3, 14).all_day)
                    .sum(:total_cents)
      RUBY
      fix_note: "Ask for a time range, so the existing index on completed_at is used."
    ),
    Change.new(
      id: "issue-badge", number: 427, title: "Open issue count in the header",
      endpoint: "every page", expect: "records",
      story: "One query, so a query counter stays quiet. It builds a Ruby object for every issue to count a few.",
      base: <<~RUBY,
        Vehicle.where(account_id: 7).count
      RUBY
      head: <<~RUBY,
        Issue.where(vehicle_id: Vehicle.where(account_id: 7))
             .to_a.count { |i| i.state == "open" }
      RUBY
      fix: <<~RUBY,
        Issue.where(vehicle_id: Vehicle.where(account_id: 7))
             .where(state: "open").count
      RUBY
      fix_note: "Let the database count."
    ),
    Change.new(
      id: "fuel-export", number: 431, title: "Page through the fuel export",
      endpoint: "GET /exports/fuel?page=401", expect: "rows_read",
      story: "Uses the primary key index, yet OFFSET still reads and throws away every earlier row.",
      base: <<~RUBY,
        FuelEntry.order(:id).limit(50).pluck(:id)
      RUBY
      head: <<~RUBY,
        FuelEntry.order(:id).offset(20_000).limit(50).pluck(:id)
      RUBY
      fix: <<~RUBY,
        FuelEntry.where("id > ?", 20_000).order(:id).limit(50).pluck(:id)
      RUBY
      fix_note: "Page by the last id seen instead of by offset."
    ),
    Change.new(
      id: "vin-lookup", number: 436, title: "VIN lookup for the mobile app",
      endpoint: "GET /vehicles/lookup", expect: nil,
      story: "A healthy change. The gate has to let it through.",
      base: <<~RUBY,
        Vehicle.where(account_id: 7).order(:id).limit(1).pluck(:id, :name)
      RUBY
      head: <<~RUBY,
        Vehicle.where(vin: "VIN000001234").pluck(:id, :name)
      RUBY
    )
  ].freeze

  def self.find(id) = ALL.find { |c| c.id == id }
end
