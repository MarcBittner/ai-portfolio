ENV["RAILS_ENV"] ||= "test"
ENV.delete("LLM_GATEWAY_URL")
require_relative "../config/environment"
require "rails/test_help"

ActiveRecord::Schema.verbose = false
load Rails.root.join("db/schema.rb")

module Sample
  def bakery(**overrides)
    SubmissionsController::SAMPLES["bakery"].merge(overrides)
  end

  def submit(**overrides)
    QuoteWorkflow.new.submit(Submission.new(bakery(**overrides)))
  end
end

ActiveSupport::TestCase.include(Sample)
