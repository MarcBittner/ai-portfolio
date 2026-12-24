class ErpSyncJob
  include Sidekiq::Job
  MAX_TRIES = 4
  # Timeouts are rescheduled here: Sidekiq's own retry adds up to tens of seconds of jitter.
  sidekiq_options queue: "erp"

  def perform(sync_id)
    ActiveRecord::Base.connection_pool.with_connection do
      sync = ErpSync.find_by(id: sync_id)
      next if sync.nil? || sync.state == "synced"

      sync.increment!(:attempts)
      attempt(sync)
    end
  end

  private

  def attempt(sync)
    desk = sync.desk
    payment = sync.payment
    ref, found = SimulatedErp.create_receipt!(desk, external_id: "pay-#{payment.id}", amount_cents: payment.amount_cents, attempt: sync.attempts)
    sync.update!(state: "synced", erp_ref: ref, last_error: nil)
    desk.log!("erp sync", "#{payment.bank_trace}: #{found ? "ERP already had it (#{ref}), no second receipt" : "created #{ref}"}", payment)
  rescue SimulatedErp::Timeout => e
    give_up = sync.attempts >= MAX_TRIES
    sync.update!(state: give_up ? "dead" : "retrying", last_error: e.message)
    desk.log!("erp sync", "#{payment.bank_trace}: try #{sync.attempts} failed. #{e.message}", payment)
    self.class.perform_in(1, sync.id) unless give_up
  rescue SimulatedErp::Rejected => e
    # A business rejection will not fix itself, so it is not retried.
    sync.update!(state: "dead", last_error: e.message)
    desk.log!("erp sync", "#{payment.bank_trace}: rejected. #{e.message}", payment)
  end
end
