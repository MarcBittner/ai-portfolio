require "test_helper"
class SmokeTest < ActiveSupport::TestCase
  test "postgres and redis" do
    assert_equal 1, ActiveRecord::Base.connection.select_value("select 1").to_i
    assert_equal "PONG", Redis.new(url: ENV.fetch("REDIS_URL")).ping
  end
end
