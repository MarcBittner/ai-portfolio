# A model writes the sentence; code decides whether it may be shown. Every number in the
# reply must be one the importer computed, otherwise the templated sentence is used.
class FinanceNote
  SYSTEM = "You write a two sentence note for a travel agency finance team about a supplier commission statement import. " \
           "Use only the numbers given. Plain text, no lists."

  def self.call(import, visitor: "")
    facts = facts(import)
    template = template(import, facts)
    reply = Gateway.chat(SYSTEM, facts.map { |k, v| "#{k}: #{v}" }.join("\n"), visitor: visitor, max_tokens: 90)
    if reply && !reply.text.strip.empty? && numbers_ok?(reply.text, facts)
      [reply.text.strip, "model (#{reply.tier}); numbers checked against the ledger"]
    else
      why = reply ? "model text failed the number check" : "no model answered"
      [template, "template (#{why})"]
    end
  end

  def self.facts(import)
    c = import.currency || ""
    f = ->(cents) { Normalizer.format_cents(cents) }
    {
      "supplier statement total" => "#{f.(import.control_total_cents)} #{c}",
      "commission accepted into the ledger" => "#{f.(import.accepted_total_cents)} #{c}",
      "commission on rejected lines" => "#{f.(import.rejected_total_cents)} #{c}",
      "unexplained difference" => "#{f.(import.unexplained_cents)} #{c}",
      "lines accepted" => import.rows_ok + import.rows_skipped,
      "lines rejected" => import.rows_rejected
    }
  end

  def self.template(import, facts)
    head = "#{facts['lines accepted']} lines accepted for #{facts['commission accepted into the ledger']}, " \
           "#{facts['lines rejected']} rejected carrying #{facts['commission on rejected lines']}."
    tail = import.balanced? ? "The statement total of #{facts['supplier statement total']} is fully explained." :
                              "The statement total of #{facts['supplier statement total']} is off by #{facts['unexplained difference']} that no rejected line explains: hold posting."
    "#{head} #{tail}"
  end

  def self.numbers_ok?(text, facts)
    allowed = facts.values.join(" ").scan(/-?\d[\d,]*\.?\d*/).map { |n| n.delete(",").sub(/\.\z/, "") }.to_set
    text.scan(/-?\d[\d,]*\.?\d*/).map { |n| n.delete(",").sub(/\.\z/, "") }.all? { |n| allowed.include?(n) }
  end
end
