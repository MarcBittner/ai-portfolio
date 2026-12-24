module Matching
  def self.run!(payment)
    return payment if payment.status == "posted"
    proposal = Matcher.new(payment).call
    payment.update!(status: proposal["status"], proposal:)
    payment.desk.log!("matcher", "#{payment.bank_trace}: #{proposal["status"]}. #{proposal["how"]}", payment)
    payment
  end
end
