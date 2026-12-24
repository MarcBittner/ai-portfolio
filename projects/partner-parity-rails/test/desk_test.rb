require "test_helper"

class DeskTest < ActionDispatch::IntegrationTest
  setup { Simulator.reset! }

  test "the page and the steps render" do
    get "/"
    assert_response :success
    assert_select "h1", /product, stock, orders and fulfilment/

    perform_enqueued_jobs do
      %w[catalog_change pull_catalog order webhooks ship webhooks].each { post "/steps/#{_1}" }
    end
    get "/api/v1/parity"
    assert_equal [], response.parsed_body["drift"]
  end
end
