# Card processing at 2.9% + 30c. When the donor covers it, the total is grossed up so the nonprofit nets the gift.
# app/javascript/donation_form.js repeats this arithmetic; the server rejects a total that disagrees.
module Fee
  def self.total_cents(amount_cents, cover:)
    cover ? ((amount_cents + 30) * 1000 + 970) / 971 : amount_cents
  end
end
