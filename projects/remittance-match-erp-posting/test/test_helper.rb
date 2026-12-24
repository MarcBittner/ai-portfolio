ENV["RAILS_ENV"] = "test"
require_relative "../config/environment"
load Rails.root.join("db/schema.rb")
require "minitest/autorun"
require "rails/test_help"
require "sidekiq/testing"

ActiveRecord::Schema.verbose = false

class ActiveSupport::TestCase
  self.use_transactional_tests = false

  setup do
    Desk.delete_all
    Sidekiq::Testing.fake!
    Sidekiq::Job.clear_all
    Llm.client = ->(*) { raise Llm::Unavailable, "off in tests" }
  end

  def pay(desk, trace, channel = nil)
    scope = desk.payments.where(bank_trace: trace).order(:id)
    channel ? scope.find_by!(channel:) : scope.first!
  end

  # Fake mode keeps a rescheduled job in the same queue, so drain runs every try.
  def drain = ErpSyncJob.drain
end
