require "test_helper"

class ParityTest < ActiveSupport::TestCase
  test "seeded records agree" do
    assert_empty drifted
  end

  test "pull applies their changes once and translates their fields" do
    Simulator.reprice_and_add_style
    assert_includes drifted, %w[product BAG-01]

    PullJob.perform_now("catalog")
    PullJob.perform_now("catalog")

    assert_equal 125_000, Product.find_by!(sku: "BAG-01").price_cents
    assert_equal "USD", Product.find_by!(sku: "SCARF-01").currency
    assert_empty drifted.select { _1.first == "product" }
  end

  test "duplicate and out of order webhooks leave the newest stock count" do
    Simulator.warehouse_recounts
    results = Simulator.deliver(:messy)
    run_jobs

    assert_equal %i[accepted duplicate accepted duplicate], results
    assert_equal 11, StockItem.find_by!(sku: "KNIT-12").on_hand
    assert_equal %w[applied stale], InboxEvent.order(:id).pluck(:result)
    assert_empty drifted
  end

  test "an order is reserved, charged once, shipped, and lost webhooks are repaired by reconcile" do
    number = Simulator.marketplace_order
    Simulator.deliver
    run_jobs
    assert_equal "paid", Order.find_by!(number: number).state
    assert_equal :duplicate, PlaceOrder.call(number: number, sku: "BOOT-07", quantity: 1)
    assert_equal 64_000, Order.find_by!(number: number).charged_cents

    Simulator.warehouse_ships
    Simulator.deliver(:lost)
    assert_includes drifted, ["fulfillment", number]

    Simulator.reconcile
    run_jobs
    assert_equal "shipped", Order.find_by!(number: number).state
    assert_equal [8, 0], StockItem.find_by!(sku: "BOOT-07").then { [_1.on_hand, _1.reserved] }
    assert_empty drifted
  end

  test "every change to stock sends the marketplace its own message, even while one is waiting" do
    2.times { Outbound.availability("BAG-01") }
    assert_equal 2, OutboundMessage.count
  end

  test "a shipped order cannot go back" do
    order = Order.create!(number: "X", sku: "BAG-01", quantity: 1, state: "shipped")
    assert_raises(Order::IllegalTransition) { order.paid! }
  end

  test "a marketplace outage ends in the dead letter list and replay clears it" do
    Switch.set("marketplace_down", true)
    Simulator.warehouse_recounts
    Simulator.deliver
    run_jobs
    assert_equal ["dead"], OutboundMessage.pluck(:state).uniq
    assert_includes drifted, %w[availability KNIT-12]

    DeskController.recover
    run_jobs
    assert_empty drifted
  end

  test "an unsigned webhook changes nothing" do
    body = JSON.generate(id: "evt-x", kind: "stock", version: 99, data: { item_code: "BAG-01", qty_on_shelf: "0" })
    assert_equal :bad_signature, Inbox.receive("warehouse", body, "nope")
    assert_equal 0, InboxEvent.count
  end
end
