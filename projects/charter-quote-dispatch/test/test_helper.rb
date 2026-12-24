ENV["RAILS_ENV"] ||= "test"
require_relative "../config/environment"
require "rails/test_help"

class ActiveSupport::TestCase
  NOW = Time.utc(2030, 3, 4, 14, 0)

  def fleet = SampleFleet.create!(SecureRandom.hex(8), now: NOW)
  def tail(workspace, number) = workspace.aircraft.find_by!(tail: number)

  def engine(workspace, origin, destination, hours, passengers = 4)
    QuoteEngine.new(workspace, origin: origin, destination: destination, departs_at: NOW + hours.hours, passengers: passengers)
  end

  def save_quote(workspace, option, engine_args)
    workspace.quotes.create!(aircraft_id: option[:aircraft_id], price: option[:price], plan: option, **engine_args)
  end
end
