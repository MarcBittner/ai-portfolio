# Runs from crontab on one EC2 host at 15:30 ET.
class AchOriginator
  LOCK = "/var/run/ach_originator.pid"

  def run
    abort "already running" if File.exist?(LOCK)
    File.write(LOCK, Process.pid)

    PaymentBatch.due_today.find_each do |payment|
      BankClient.submit(payment.account_token, payment.amount_cents)
      payment.update!(state: "submitted")
    end

    File.delete(LOCK)
  end
end
