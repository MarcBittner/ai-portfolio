class ReminderJob < ApplicationJob
  queue_as :low

  def perform(invoice_id)
    invoice = Invoice.find(invoice_id)
    return if invoice.paid?

    Reminder.find_or_create_by!(invoice_id: invoice.id, day: Date.current) do |reminder|
      reminder.channel = "sms"
    end
    Rails.logger.info("reminder queued for #{invoice.id}")
  end
end
