class ApplyEventJob < ApplicationJob
  retry_on ActiveRecord::Deadlocked, wait: 1.second, attempts: 3

  def perform(inbox_id)
    event = InboxEvent.find_by(id: inbox_id)
    return unless event&.result == "queued"

    result = Ingest.call(event.partner, event.kind, event.key, event.version, event.data)
    event.update!(result: result)
    JournalEntry.note("webhook", "#{event.partner} #{event.kind} #{event.key} v#{event.version}: #{result.to_s.tr('_', ' ')}")
  end
end
