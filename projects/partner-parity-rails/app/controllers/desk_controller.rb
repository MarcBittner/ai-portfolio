class DeskController < ActionController::Base
  STEPS = {
    "catalog_change" => -> { Simulator.reprice_and_add_style },
    "pull_catalog" => -> { pull("catalog") },
    "recount" => -> { Simulator.warehouse_recounts },
    "webhooks" => -> { Simulator.deliver },
    "webhooks_messy" => -> { Simulator.deliver(:messy) },
    "webhooks_lost" => -> { Simulator.deliver(:lost) },
    "order" => -> { Simulator.marketplace_order },
    "last_item" => -> { LastItemRace.call },
    "ship" => -> { Simulator.warehouse_ships },
    "outage" => -> { Switch.set("marketplace_down", true); JournalEntry.note("marketplace", "their API is down") },
    "recover" => -> { recover },
    "reconcile" => -> { Simulator.reconcile },
    "reset" => -> { Simulator.reset! }
  }.freeze

  class << self
    def pull(partner)
      cursor = Cursor.find_or_create_by!(partner: partner)
      cursor.update!(running: true)
      PullJob.perform_later(partner)
    end

    def recover
      Switch.set("marketplace_down", false)
      JournalEntry.note("marketplace", "their API is back: replaying the dead letter list")
      OutboundMessage.where(state: "dead").find_each do |message|
        message.update!(state: "pending")
        PublishAvailabilityJob.perform_later(message.id)
      end
    end
  end

  def show
    @report = Parity.report
    @stock = StockReport.rows
    @orders = Order.order(id: :desc).limit(8)
    @journal = JournalEntry.order(id: :desc).limit(12)
    @waiting = PartnerEvent.where(pushed: false, partner: %w[warehouse marketplace]).count
    @dead = OutboundMessage.where(state: "dead").count
    @retrying = OutboundMessage.where(state: "retrying").count
    @down = Switch.on?("marketplace_down")
  end

  def step
    action = STEPS[params[:step]]
    return head(:not_found) unless action

    # The demo is public and shared, so it starts over before the tables can grow without limit.
    Simulator.reset! if PartnerEvent.count > 600 || JournalEntry.count > 1000
    action.call
    settle
    # A relative Location keeps the visitor on the public hostname when a proxy rewrites Host.
    head :see_other, location: root_path(anchor: params[:at].presence)
  end

  private

  # Give the workers a moment so the page shows the outcome. A retrying push is left to carry on.
  def settle
    60.times do
      busy = InboxEvent.where(result: "queued").exists? || Cursor.where(running: true).exists? ||
        (!Switch.on?("marketplace_down") && OutboundMessage.where(state: %w[pending retrying]).exists?)
      break unless busy

      sleep 0.1
    end
  end
end
