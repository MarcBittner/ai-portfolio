# Posts a matched payment exactly once: one transaction, row locks, and a stored reply per idempotency key.
class Poster
  Result = Struct.new(:http_status, :body, :replayed)

  def self.post(desk, payment_id, key:, actor:, approval: nil)
    return Result.new(400, { "error" => "Idempotency-Key header is required" }, false) if key.blank?

    fingerprint = Digest::SHA256.hexdigest("#{payment_id}|#{approval}")
    result = nil
    Payment.transaction do
      # Serialises every request that carries this key, including ones arriving at the same instant.
      lock_key = Payment.connection.quote("#{desk.id}:#{key}")
      Payment.connection.execute("SELECT pg_advisory_xact_lock(hashtextextended(#{lock_key}, 0))")
      if (seen = IdempotencyKey.find_by(desk_id: desk.id, key:))
        result = seen.fingerprint == fingerprint ? Result.new(200, seen.response, true) :
                   Result.new(422, { "error" => "This key was used for a different request" }, false)
      else
        result = apply(desk, payment_id, actor, approval)
        IdempotencyKey.create!(desk_id: desk.id, key:, fingerprint:, response: result.body) if result.http_status == 201
      end
    end
    ErpSyncJob.perform_async(result.body["sync_id"]) if result.http_status == 201
    result
  end

  def self.apply(desk, payment_id, actor, approval)
    payment = desk.payments.lock.find(payment_id)
    proposal = payment.proposal
    return refuse("Already posted") if payment.status == "posted"
    return refuse("Match this payment first") unless proposal && %w[ready review].include?(payment.status)
    return refuse("Nothing to apply") if proposal["lines"].empty?
    return refuse("A person must give a reason to approve this match") if payment.status == "review" && approval.blank?

    invoices = desk.invoices.lock.order(:id).where(id: proposal["lines"].map { _1["invoice_id"] }).index_by(&:id)
    proposal["lines"].each do |l|
      invoice = invoices.fetch(l["invoice_id"])
      total = l["cash_cents"] + l["discount_cents"]
      return refuse("Invoice #{invoice.number} changed since the match; match it again") if total > invoice.open_cents
    end

    entry = ->(account, debit, credit, invoice_id = nil) do
      LedgerEntry.create!(desk_id: desk.id, payment_id: payment.id, invoice_id:, account:, debit_cents: debit, credit_cents: credit) if (debit + credit).positive?
    end
    entry.call("cash", payment.amount_cents, 0)
    proposal["lines"].each do |l|
      total = l["cash_cents"] + l["discount_cents"]
      invoices.fetch(l["invoice_id"]).decrement!(:open_cents, total)
      entry.call("discounts", l["discount_cents"], 0, l["invoice_id"])
      entry.call("receivables", 0, total, l["invoice_id"])
    end
    entry.call("unapplied_cash", 0, proposal["unapplied_cents"])

    payment.update!(status: "posted")
    sync = ErpSync.create!(desk_id: desk.id, payment_id: payment.id)
    desk.log!(actor, "#{payment.bank_trace}: posted #{Money.format(payment.amount_cents)}#{". Reason: #{approval}" if approval.present?}", payment)
    Result.new(201, { "payment_id" => payment.id, "status" => "posted", "sync_id" => sync.id,
                      "applied" => proposal["lines"].map { _1.slice("number", "cash_cents", "discount_cents") },
                      "unapplied_cents" => proposal["unapplied_cents"] }, false)
  end

  def self.refuse(message) = Result.new(409, { "error" => message }, false)
  private_class_method :apply, :refuse
end
