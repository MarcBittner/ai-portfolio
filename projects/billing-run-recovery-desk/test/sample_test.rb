require "minitest/autorun"
require_relative "../script/sample"

class SampleTest < Minitest::Test
  def test_the_committed_sample_is_what_the_script_and_the_price_book_give
    Sample.new.files.each do |name, body|
      assert_equal File.read(File.expand_path("../sample/#{name}", __dir__)), body, "run ruby script/sample.rb again: #{name}"
    end
  end
end
