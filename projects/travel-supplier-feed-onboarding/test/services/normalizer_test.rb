require "test_helper"

class NormalizerTest < ActiveSupport::TestCase
  test "amounts in US, European and minor-unit shapes" do
    assert_equal 124_000, Normalizer.cents("1,240.00", "Rev")
    assert_equal 129_900, Normalizer.cents("1.299,00", "Preis")
    assert_equal 8_800, Normalizer.cents("88,00", "Provision")
    assert_equal 48_900, Normalizer.cents(48_900, "fare.commission_minor")
    assert_equal(-28_000, Normalizer.cents(-28_000, "fare.commission_minor"))
  end

  test "bad amounts raise" do
    assert_raises(Normalizer::Invalid) { Normalizer.cents("abc", "x") }
    assert_raises(Normalizer::Invalid) { Normalizer.cents("", "x") }
  end

  test "dates in three formats, impossible ones rejected" do
    assert_equal Date.new(2027, 3, 14), Normalizer.date("03/14/2027")
    assert_equal Date.new(2027, 3, 14), Normalizer.date("14.03.2027")
    assert_equal Date.new(2027, 3, 14), Normalizer.date("2027-03-14")
    assert_raises(Normalizer::Invalid) { Normalizer.date("13/45/2027") }
    assert_raises(Normalizer::Invalid) { Normalizer.date("soon") }
  end

  test "format_cents" do
    assert_equal "1,876.05 USD", Normalizer.format_cents(187_605, "USD")
    assert_equal "-280.00", Normalizer.format_cents(-28_000)
  end
end
