# Our side of push: tell the marketplace what it may sell. The job reads the current figure when it
# sends, so a late retry can never publish an old number.
class Outbound
  def self.availability(sku)
    message = OutboundMessage.create!(partner: "marketplace", sku: sku)
    PublishAvailabilityJob.perform_later(message.id)
  end
end
