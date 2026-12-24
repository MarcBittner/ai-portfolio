# The model phrases a note to the payer; a dollar figure that code did not compute rejects the draft.
module CustomerNote
  PROMPT = "You write for a distributor's receivables team. In two short, polite sentences to the customer, say what was received, " \
           "what is still open and why, and ask them to confirm. Write to them as \"you\". No greeting, no signature, no labels. Use only the dollar figures given."
  FIGURE = /\$[\d,]+(?:\.\d{2})?/

  def self.draft(payment)
    proposal = payment.proposal || {}
    lines = proposal.fetch("lines", [])
    balance = payment.desk.invoices.where(id: lines.map { _1["invoice_id"] }).sum(:open_cents)
    balance -= lines.sum { _1["cash_cents"] + _1["discount_cents"] } unless payment.status == "posted"
    facts = proposal.fetch("flags", []).join(" ")
    allowed = [payment.amount_cents, balance, proposal["unapplied_cents"].to_i] + facts.scan(FIGURE).map { cents(_1) }
    reply = Llm.chat(payment.desk, PROMPT,
                     "Customer: #{payment.customer}\nPaid: #{Money.format(payment.amount_cents)}\nStill open: #{Money.format(balance)}\nIssue: #{facts}\nNote:",
                     max_tokens: 60)
    stray = reply.text.scan(FIGURE).reject { allowed.include?(cents(_1)) }
    return "#{template(payment, balance)} (Template used: the model wrote #{stray.join(", ")}, which is not a computed figure.)" if stray.any?

    "#{reply.text.strip} (Drafted by #{reply.source}; not sent.)"
  rescue Llm::Unavailable => e
    "#{template(payment, balance)} (Template used: #{e.message}.)"
  end

  def self.template(payment, balance)
    "We received your payment of #{Money.format(payment.amount_cents)}. #{Money.format(balance)} is still open on the invoices it covers; please confirm the difference."
  end

  def self.cents(figure) = (figure.delete("$,").to_r * 100).to_i
end
