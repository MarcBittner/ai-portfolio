class BillingController < ApplicationController
  MONTH = /\A\d{4}-\d{2}\z/

  def index
    @families = Family.includes(:ledger_entries, students: :enrollments).order(:name)
    @month = Date.current.strftime("%Y-%m")
  end

  def run
    month = params[:month].to_s
    month = Date.current.strftime("%Y-%m") unless month.match?(MONTH)
    MonthlyInvoiceJob.perform_later(month)
    render turbo_stream: turbo_stream.replace("invoice-run", partial: "billing/queued", locals: { month: month })
  end

  def pay
    family = Family.find(params[:family_id])
    cents = (params[:amount].to_s.delete(",").to_f * 100).round
    key = params[:key].to_s.strip
    if cents <= 0 || key.length < 6
      @error = "Enter an amount above zero and a payment key of at least 6 characters."
    else
      begin
        @entry, @duplicate = LedgerEntry.post!(family: family, kind: "payment", amount_cents: -cents, memo: "Payment received", key: "payment:#{key}")
        AuditEvent.record(subject: "family:#{family.id}", actor: actor, action: @duplicate ? "payment replay ignored" : "payment posted", detail: "#{money_text(cents)} key #{key}")
      rescue LedgerEntry::KeyReused => e
        @error = e.message
      end
    end
    @family = family.reload
    render turbo_stream: turbo_stream.replace("family-#{family.id}", partial: "billing/family",
                                                                     locals: { family: @family, error: @error, duplicate: @duplicate, key: key })
  end

  private

  def money_text(cents) = format("$%.2f", cents / 100.0)
end
