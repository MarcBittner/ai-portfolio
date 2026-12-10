# Answers a support ticket from the change log. Code finds the cause; the model only words it, and is checked.
module Explain
  TICKET = "Electrician: \"I marked the rough-in (T-102) done on my phone, but the office says it is blocked. Did the app lose my update?\""
  SYSTEM = "You are a support engineer for a jobsite task app. Using only the numbered facts, answer the ticket in at " \
           "most three short sentences of plain English. Cite the changes you rely on exactly like [#2]. Never invent a number."

  def self.facts(uid = "T-102")
    Change.where(task_uid: uid).order(:id).map do |c|
      { id: c.id, text: "[##{c.id}] #{c.device} (API #{c.api_version}, last synced at #{c.base_seq}) sent " \
                        "#{c.fields.map { |k, v| "#{k}=#{v}" }.join(', ')}: #{c.outcome}; #{c.detail}." }
    end
  end

  def self.rules_answer(uid = "T-102")
    held = Change.where(task_uid: uid, outcome: "conflict").order(:id).last
    return "The log shows no held edit for #{uid}." unless held

    c = held.conflicts.order(:id).first
    cause = Change.where(task_uid: uid).where("id < ?", held.id).order(:id).to_a.reverse.find { |x| x.fields.key?(c.field) }
    "Your update was not lost: it arrived as change [##{held.id}] and is held for review. " \
      "#{cause ? "The #{cause.device} set #{c.field} to #{c.server_value} in change [##{cause.id}] while you were offline" : "#{c.field} changed while you were offline"}, " \
      "so the app did not overwrite either value."
  end

  # Rejects a reply that cites nothing, cites a change that is not in the log, or never cites the held edit.
  def self.verify(text, ids, held_id)
    cited = text.scan(/#(\d+)/).flatten.map(&:to_i).uniq
    return "cites no change" if cited.empty?
    return "cites a change that does not exist" unless (cited - ids).empty?
    return "does not cite the held edit" if held_id && !cited.include?(held_id)

    nil
  end

  def self.call(visitor: "")
    facts = self.facts
    return { "answer" => "No changes yet. Run steps 1 to 3 first.", "source" => "rules", "facts" => [] } if facts.empty?

    held = Change.where(task_uid: "T-102", outcome: "conflict").order(:id).last&.id
    reply = Gateway.chat(SYSTEM, "Ticket: #{TICKET}\nFacts:\n#{facts.pluck(:text).join("\n")}", visitor: visitor)
    why = reply ? verify(reply.text, facts.pluck(:id), held) : "no model answered"
    result = { "facts" => facts.pluck(:text) }
    return result.merge("answer" => reply.text.strip, "source" => "model (#{reply.tier}), citations checked") unless why

    result.merge("answer" => rules_answer, "source" => "rules fallback: #{reply ? "model reply rejected, it #{why}" : why}")
  end
end
