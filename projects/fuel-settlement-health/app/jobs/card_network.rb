class CardNetworkTimeout < StandardError; end

module CardNetwork
  # Stands in for the card network: every fourth purchase captures, then the reply is lost on the first try.
  def self.capture!(purchase_id, attempt)
    raise CardNetworkTimeout, "no reply capturing purchase #{purchase_id}" if attempt.zero? && (purchase_id % 4).zero?
  end
end
