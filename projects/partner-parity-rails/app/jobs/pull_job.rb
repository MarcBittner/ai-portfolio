# Pull: read their change feed after our cursor, one page at a time. The cursor moves only after
# an event has been applied, so a crash repeats work and never skips it.
class PullJob < ApplicationJob
  PAGE = 3

  def perform(partner)
    cursor = Cursor.find_or_create_by!(partner: partner)
    results = Hash.new(0)
    pages = 0
    loop do
      page = PartnerEvent.where(partner: partner).where("id > ?", cursor.position).order(:id).limit(PAGE).to_a
      break if page.empty?

      pages += 1
      page.each do |event|
        results[Ingest.call(partner, event.kind, event.key, event.version, event.data)] += 1
        cursor.update!(position: event.id)
      end
    end
    summary = results.map { |k, v| "#{v} #{k.to_s.tr('_', ' ')}" }.join(", ").presence || "nothing new"
    JournalEntry.note("pull", "#{partner}: #{pages} page(s), #{summary}")
  ensure
    cursor&.update!(running: false)
  end
end
