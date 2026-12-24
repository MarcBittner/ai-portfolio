# Works out what a merchant owes for one billing period. Integers only: every amount is in the
# currency's smallest unit, and each division rounds half up exactly once.
module Rating
  VERSION = "v1"
  BLOCK_ORDERS = 100

  PLANS = {
    "core" => { included: 250, fee: { "USD" => 3_900, "GBP" => 3_200, "EUR" => 3_700, "AUD" => 5_900, "JPY" => 5_800 },
                block: { "USD" => 400, "GBP" => 330, "EUR" => 380, "AUD" => 600, "JPY" => 600 } },
    "growth" => { included: 1_500, fee: { "USD" => 10_500, "GBP" => 8_700, "EUR" => 9_900, "AUD" => 15_900, "JPY" => 15_800 },
                  block: { "USD" => 300, "GBP" => 250, "EUR" => 280, "AUD" => 450, "JPY" => 450 } },
    "scale" => { included: 4_000, fee: { "USD" => 39_900, "GBP" => 32_900, "EUR" => 37_900, "AUD" => 59_900, "JPY" => 59_800 },
                 block: { "USD" => 250, "GBP" => 210, "EUR" => 240, "AUD" => 380, "JPY" => 380 } },
    "volume" => { included: 25_000, fee: { "USD" => 185_000, "GBP" => 152_000, "EUR" => 175_000, "AUD" => 279_000, "JPY" => 278_000 },
                  block: { "USD" => 120, "GBP" => 100, "EUR" => 115, "AUD" => 180, "JPY" => 180 } }
  }.freeze

  module_function

  def answer(request)
    { "version" => VERSION, "results" => request.fetch("invoices").map { |row| rate(row) } }
  end

  def rate(row)
    id = row["invoice_id"]
    plan = PLANS[row["plan"]] or return failure(id, "plan #{row['plan'].inspect} is not in the price book")
    fee = plan[:fee][row["currency"]] or return failure(id, "the price book has no #{row['currency']} price for #{row['plan']}")
    orders, days, period, credit, tax_bps = row.values_at("orders", "service_days", "period_days", "credit_minor", "tax_bps")
    return failure(id, "orders must be a whole number, 0 or more") unless count?(orders)
    unless count?(days) && count?(period) && period.positive? && days <= period
      return failure(id, "service_days must be between 0 and period_days")
    end
    return failure(id, "credit_minor must be a whole number, 0 or more") unless count?(credit)
    return failure(id, "tax_bps must be between 0 and 10000") unless count?(tax_bps) && tax_bps <= 10_000

    base = half_up(fee * days, period)
    blocks = [orders - plan[:included], 0].max.ceildiv(BLOCK_ORDERS)
    order_fee = blocks * plan[:block][row["currency"]]
    used = [credit, base + order_fee].min
    taxable = base + order_fee - used
    tax = half_up(taxable * tax_bps, 10_000)

    lines = [line(days == period ? "#{row['plan']} plan" : "#{row['plan']} plan, #{days} of #{period} days", base)]
    lines << line("#{blocks} x #{BLOCK_ORDERS} orders over #{plan[:included]}", order_fee) if blocks.positive?
    lines << line("credit", -used) if used.positive?
    lines << line("tax #{format('%.2f', tax_bps / 100.0)}%", tax) if tax.positive?
    { "invoice_id" => id, "due_minor" => taxable + tax, "credit_left_minor" => credit - used, "lines" => lines }
  end

  def count?(value) = value.is_a?(Integer) && !value.negative?
  def half_up(numerator, denominator) = (2 * numerator + denominator) / (2 * denominator)
  def line(label, minor) = { "label" => label, "minor" => minor }
  def failure(id, message) = { "invoice_id" => id, "error" => message }
end
