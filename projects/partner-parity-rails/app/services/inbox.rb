# Webhooks are checked, written down once, and applied by a worker. The unique index on
# (partner, event_id) is what makes a second delivery harmless.
class Inbox
  def self.receive(partner, body, signature)
    return :bad_signature unless Signature.valid?(body, signature)

    event = JSON.parse(body)
    mapping = Connectors.find(partner)&.inbound_mappings&.[](event["kind"])
    return :unsupported unless mapping&.by&.include?(:push)

    data = event.fetch("data")
    row = InboxEvent.insert(
      { partner: partner, event_id: event.fetch("id"), kind: event["kind"], key: data.fetch(mapping.key_field),
        version: event.fetch("version"), data: data },
      unique_by: %i[partner event_id], returning: :id
    )
    if row.rows.empty?
      JournalEntry.note("webhook", "#{partner} #{event['id']} arrived again: ignored")
      return :duplicate
    end

    ApplyEventJob.perform_later(row.rows.first.first)
    :accepted
  rescue JSON::ParserError, KeyError, TypeError
    :bad_request
  end
end
