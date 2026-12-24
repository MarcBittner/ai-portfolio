require "test_helper"

class RaceTest < ActiveSupport::TestCase
  self.use_transactional_tests = false

  teardown { Simulator.reset! }

  test "two buyers cannot both get the last bag" do
    results = LastItemRace.call
    assert_equal %i[refused_no_stock reserved], results.sort
    assert_equal 1, StockItem.find_by!(sku: "BAG-01").reserved
  end
end
