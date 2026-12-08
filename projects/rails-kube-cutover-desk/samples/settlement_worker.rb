class SettlementWorker
  include Sidekiq::Job

  def perform(settlement_id)
    settlement = Settlement.find(settlement_id)

    ActiveRecord::Base.transaction do
      settlement.transactions.each do |txn|
        BankClient.submit(txn.account_token, txn.net_cents)
        txn.update!(settled_at: Time.current)
      end
      File.open("/var/app/shared/settlements/#{settlement.id}.csv", "w") do |f|
        f.write(settlement.to_csv)
      end
    end
  end
end
