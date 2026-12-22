ENV["RAILS_ENV"] ||= "test"
require_relative "../config/environment"
require "rails/test_help"

class ActiveSupport::TestCase
  fixtures :all

  def donation_params(**over)
    { name: "New Donor", email: "new.donor@example.org", amount_cents: 3500, frequency: "once", card: "approves" }.merge(over)
  end
end
