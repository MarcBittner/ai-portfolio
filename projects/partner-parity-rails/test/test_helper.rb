ENV["RAILS_ENV"] = "test"
require_relative "../config/environment"
require "rails/test_help"

class ActiveSupport::TestCase
  include ActiveJob::TestHelper

  setup { Simulator.reset! }

  def drifted = Parity.report[:drift].map { [_1.kind, _1.key] }.uniq

  def run_jobs
    perform_enqueued_jobs while queue_adapter.enqueued_jobs.any?
  end
end
