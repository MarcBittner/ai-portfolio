class DeskController < ApplicationController
  protect_from_forgery with: :exception
  before_action :load_desk
  before_action :load_payment, only: %i[match approve resend race note replay]
  after_action { response.headers["cache-control"] = "private, no-store" }

  def show
    @payments = @desk.payments.includes(:erp_sync).order(:id).to_a
    @invoices = @desk.invoices.order(:number)
    @books = Reconciliation.new(@desk)
    @events = @desk.audit_events.order(id: :desc).limit(14)
    @working = @payments.any? { %w[queued retrying].include?(_1.erp_sync&.state) }
  end

  def batch
    posted = 0
    @desk.payments.where(status: "new").order(:id).each do |p|
      Matching.run!(p)
      posted += 1 if p.status == "ready" && Poster.post(@desk, p.id, key: key_for(p), actor: "batch").http_status == 201
    end
    back "Batch done: #{posted} posted without a person. The rest wait below with their reason."
  end

  def match
    Matching.run!(@payment)
    back "#{@payment.bank_trace} matched: #{@payment.status}.", @payment
  end

  def approve
    result = Poster.post(@desk, @payment.id, key: key_for(@payment), actor: "reviewer", approval: params[:reason].to_s.strip.first(120))
    back(result.body["error"] || "#{@payment.bank_trace} posted.", @payment)
  end

  def resend
    stored = IdempotencyKey.find_by(desk_id: @desk.id, key: key_for(@payment))
    return back("Nothing to resend yet.", @payment) unless stored

    reason = @desk.audit_events.where(payment_id: @payment.id).where("message LIKE '%Reason: %'").pick(:message).to_s[/Reason: (.*)/, 1]
    result = Poster.post(@desk, @payment.id, key: stored.key, actor: "reviewer", approval: reason)
    back(result.replayed ? "Same key sent again: the stored reply came back and nothing new was posted." : result.body["error"].to_s, @payment)
  end

  def race
    return back("Match a ready payment first.", @payment) unless @payment.status == "ready"

    id = @payment.id
    results = Array.new(5) do
      Thread.new do
        ActiveRecord::Base.connection_pool.with_connection { Poster.post(Desk.find(@desk.id), id, key: key_for(@payment), actor: "race") }
      end
    end.map(&:value)
    back "5 requests at once: #{results.count { _1.http_status == 201 }} posted, #{results.count(&:replayed)} got the stored reply.", @payment
  end

  def note
    @payment.update!(note: CustomerNote.draft(@payment))
    back "Note drafted for #{@payment.bank_trace}.", @payment
  end

  def replay
    sync = @payment.erp_sync
    return back("Nothing to replay.", @payment) unless sync&.state == "dead"

    sync.update!(state: "queued", attempts: 0)
    ErpSyncJob.perform_async(sync.id)
    back "#{@payment.bank_trace} queued again.", @payment
  end

  def erp
    @desk.update!(erp_mode: params[:mode]) if Desk::ERP_MODES.key?(params[:mode])
    back "ERP behaviour: #{Desk::ERP_MODES[@desk.erp_mode]}."
  end

  def reset
    @desk.destroy
    session.delete(:desk)
    redirect_to root_path, notice: "Fresh sample data."
  end

  private

  def load_desk
    @desk = Desk.find_by(token: session[:desk])
    return if @desk

    @desk = Desk.open!
    session[:desk] = @desk.token
  end

  def load_payment
    @payment = @desk.payments.find_by(id: params[:id])
    back("That payment is gone; here is the current list.") unless @payment
  end

  def key_for(payment) = "post-payment-#{payment.id}"

  def back(message, payment = nil)
    redirect_to root_path(anchor: payment && "p#{payment.id}"), notice: message, status: :see_other
  end
end
