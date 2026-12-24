class PublishAvailabilityJob < ApplicationJob
  class MarketplaceDown < StandardError; end

  MAX_ATTEMPTS = 3

  retry_on MarketplaceDown, wait: 2.seconds, attempts: MAX_ATTEMPTS do |job, _error|
    OutboundMessage.where(id: job.arguments.first).update_all(state: "dead")
    JournalEntry.note("push", "gave up on the marketplace after #{MAX_ATTEMPTS} tries: kept in the dead letter list")
  end

  def perform(message_id)
    message = OutboundMessage.find_by(id: message_id)
    return unless message && message.state != "sent"

    message.increment!(:attempts)
    if Switch.on?("marketplace_down")
      message.update!(state: "retrying")
      JournalEntry.note("push", "marketplace did not answer for #{message.sku}, try #{message.attempts}")
      raise MarketplaceDown
    end

    mapping = Connectors::Marketplace.outbound_mappings.fetch("availability")
    available = nil
    # The lock keeps two sends of one SKU in order, so an older figure cannot land last.
    StockItem.transaction do
      available = StockItem.lock.find_by!(sku: message.sku).available
      body = mapping.denormalize("available" => available).merge(mapping.key_field => message.sku)
      Simulator.marketplace_receives(message.sku, body)
      message.update!(state: "sent", body: body)
    end
    JournalEntry.note("push", "told the marketplace #{message.sku} has #{available} to sell")
  end
end
