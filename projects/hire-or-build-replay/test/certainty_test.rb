require "test_helper"

class CertaintyTest < ActiveSupport::TestCase
  test "no difference in n cases gives 1 - 0.05^(1/n)" do
    assert_in_delta 0.0295, Certainty.worst_rate(0, 100), 0.0001
    assert_in_delta 0.0199, Certainty.worst_rate(0, 149), 0.0001
  end

  test "3 of 100 may still be 7.57 %, the published one-sided limit" do
    assert_in_delta 0.0757, Certainty.worst_rate(3, 100), 0.0001
  end

  test "nothing seen proves nothing" do
    assert_equal 1.0, Certainty.worst_rate(0, 0)
  end

  test "a clean run of 149 is the shortest that supports 2 %" do
    assert_equal 149, Certainty.clean_run_needed(0.02)
    assert_operator Certainty.worst_rate(0, 148), :>, 0.02
    assert_operator Certainty.worst_rate(0, 149), :<=, 0.02
  end
end
