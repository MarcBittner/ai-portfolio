ENV["RAILS_ENV"] ||= "test"
require_relative "../config/environment"
require "rails/test_help"
require "minitest/mock"

module ActiveSupport
  class TestCase
    parallelize(workers: 1)
    setup { Seed.reset!; OpsEvent.delete_all }
  end
end
