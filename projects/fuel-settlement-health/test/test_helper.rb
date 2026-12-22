ENV["RAILS_ENV"] = "test"
require_relative "../config/environment"
require "minitest/autorun"
require "rails/test_help"

class ActiveSupport::TestCase
  self.use_transactional_tests = false
  setup { Schema.prepare!(rows: 20_000) }
end
