# Builds the invented incident in sample/. The same seed always gives the same files.
#   ruby script/sample.rb
require "csv"
require "json"
require "time"
require_relative "../rating/lib/rating"

class Sample
  START = Time.utc(2026, 12, 1, 2, 0, 5)
  DEPLOY = Time.utc(2026, 12, 1, 2, 41, 0)
  EXPORT_THROUGH = Time.utc(2026, 12, 1, 3, 0, 0)
  FIRST = %w[Amber Birch Cedar Copper Coral Dune Ember Fern Flint Harbor Hazel Indigo Juniper Linen Maple Meadow Moss Olive Opal Pebble Pine Quill Rowan Saffron Slate Sorrel Tansy Thistle Umber Willow].freeze
  SECOND = ["Candle Works", "Cycle Parts", "Dog Supply", "Garden Tools", "Home Linen", "Kitchenware", "Lamp Studio", "Paper Goods",
            "Running Gear", "Seed Shop", "Skate Shop", "Tea Traders", "Toy Box", "Watch Repair", "Workwear"].freeze

  # What happened to each invoice, in the order the run reached them.
  OLD_WORKER = { clean: 208, retried: 5, declined: 9, lost_write: 6, no_answer: 3, false_paid: 1 }.freeze
  NEW_WORKER = { doubled: 35, doubled_large: 1, doubled_disputed: 1, doubled_support: 1, lost_write: 22, lost_write_late: 14,
                 credit_ignored: 7, orders_ignored: 3, clean: 18, wrong_currency: 1 }.freeze
  LAST_MINUTES = { one_open_landed: 11, one_open_lost: 6, two_open_both: 2, two_open_first: 4, two_open_none: 2,
                   paid_then_open_lost: 3, paid_then_open_landed: 1 }.freeze
  NEVER_REACHED = { untouched: 43, will_decline: 2, billed_wrong: 1, nothing_due: 1, void: 1 }.freeze

  def initialize
    @random = Random.new(20_261_201)
    @invoices, @log, @charges, @later, @rated = [], [], [], [], {}
    @refunds, @declining, @call, @charge = {}, [], 0, 0
    @names = FIRST.product(SECOND).map { |pair| pair.join(" ") }.shuffle(random: @random)
  end

  def files
    build
    { "invoices.csv" => csv(@invoices), "worker.log" => log, "processor.csv" => csv(@charges),
      "later.json" => JSON.pretty_generate("charges" => @later, "refunds" => @refunds, "declining" => @declining) + "\n",
      "testdata/rated.json" => JSON.generate(@rated) + "\n" }
  end

  private

  def build
    event(START - 5, "run.started", run_id: "run-2026-12")
    phase(OLD_WORKER, START, 10.5, "2.14.3")
    event(DEPLOY, "deploy", from: "2.14.3", to: "2.15.0")
    phase(NEW_WORKER, DEPLOY + 10, 10.6, "2.15.0")
    phase(LAST_MINUTES, EXPORT_THROUGH + 10, 24.0, "2.15.0")
    phase(NEVER_REACHED, nil, 0, nil)
    @charges << { charge_id: "ch_88120", created_at: stamp(START + 1300), idempotency_key: nil, invoice_id: "manual-7731",
                  amount_minor: 4_500, currency: "USD", status: "succeeded", refunded_minor: 0 }
    @charges.sort_by! { |c| [c[:created_at], c[:charge_id]] }
  end

  def phase(counts, from, gap, version)
    @version = version
    counts.flat_map { |kind, n| [kind] * n }.shuffle(random: @random).each_with_index do |kind, i|
      @at = from && (from + (i * gap).round)
      send(kind, invoice(kind))
    end
  end

  def invoice(kind)
    plan = kind == :doubled_large ? "volume" : pick("core" => 5, "growth" => 4, "scale" => 1)
    currency = plan == "volume" || kind == :billed_wrong ? "USD" : pick("USD" => 6, "GBP" => 2, "EUR" => 1, "AUD" => 1)
    currency = "USD" if plan == "scale"
    currency = "GBP" if kind == :wrong_currency
    if kind == :untouched && !@yen
      @yen = true
      currency = "JPY"
    end
    included = Rating::PLANS[plan][:included]
    over = kind == :orders_ignored || @random.rand < 0.3
    row = { invoice_id: format("INV-12-%04d", @invoices.size + 1), merchant: @names.shift, currency: currency, status: "open", billed_minor: 0,
            plan: plan, orders: over ? included + 40 + @random.rand(700) : (included * (0.2 + @random.rand * 0.7)).round,
            service_days: 31, period_days: 31, credit_minor: 0,
            tax_bps: { "USD" => [0, 625, 825].sample(random: @random), "GBP" => 2000, "EUR" => 2100, "AUD" => 1000, "JPY" => 1000 }[currency] }
    row[:service_days] = 5 + @random.rand(20) if @random.rand < 0.06
    row[:credit_minor] = 500 * (1 + @random.rand(4)) if %i[credit_ignored billed_wrong].include?(kind) || @random.rand < 0.08
    row.merge!(credit_minor: 100_000, service_days: 31) if kind == :nothing_due
    row.merge!(service_days: 31, orders: included + 340) if kind == :orders_ignored
    row.merge!(service_days: 31) if row[:credit_minor].positive?
    @due = rate(row)
    row[:billed_minor] = @due["due_minor"]
    row[:billed_minor] = rate(row.merge(credit_minor: 0))["due_minor"] if %i[credit_ignored billed_wrong].include?(kind)
    row[:billed_minor] = rate(row.merge(orders: 0))["due_minor"] if kind == :orders_ignored
    @rated[row[:invoice_id]] = @due.slice("due_minor", "lines")
    @invoices << row
    row
  end

  def rate(row) = Rating.rate(row.transform_keys(&:to_s))

  def clean(inv)
    answered(inv, 1)
    inv[:status] = "paid"
  end

  def retried(inv)
    timeout(inv, 1)
    charge(inv, 1)
    answered(inv, 2, after: 20, id: @charges.last[:charge_id])
    inv[:status] = "paid"
  end

  def declined(inv)
    id = charge(inv, 1, status: "declined")
    respond(request(inv, 1), 1, "declined", id)
  end

  def lost_write(inv)
    timeout(inv, 1)
    charge(inv, 1)
  end

  def lost_write_late(inv)
    answered(inv, 1)
    event(@at + 7, "ledger.write_failed", invoice_id: inv[:invoice_id], error: "canceling statement due to lock timeout")
  end

  def no_answer(inv) = timeout(inv, 1)
  def false_paid(inv) = inv[:status] = "paid"

  def doubled(inv)
    timeout(inv, 1)
    charge(inv, 1)
    answered(inv, 2, after: 20)
    inv[:status] = "paid"
  end
  alias doubled_large doubled

  def doubled_disputed(inv)
    doubled(inv)
    @charges.last[:status] = "disputed"
  end

  def doubled_support(inv)
    doubled(inv)
    @refunds[@charges.last[:charge_id]] = @charges.last[:amount_minor]
  end

  alias credit_ignored clean
  alias orders_ignored clean

  def wrong_currency(inv)
    clean(inv)
    @charges.last[:currency] = "EUR"
  end

  def one_open_landed(inv)
    request(inv, 1)
    charge(inv, 1, into: @later)
  end

  def one_open_lost(inv) = request(inv, 1)

  def two_open_none(inv)
    timeout(inv, 1)
    request(inv, 2, after: 15)
  end

  def two_open_first(inv)
    two_open_none(inv)
    charge(inv, 1, into: @later)
  end

  def two_open_both(inv)
    two_open_first(inv)
    charge(inv, 2, after: 15, into: @later)
  end

  def paid_then_open_lost(inv)
    timeout(inv, 1)
    charge(inv, 1)
    request(inv, 2, after: 15)
  end

  def paid_then_open_landed(inv)
    paid_then_open_lost(inv)
    charge(inv, 2, after: 15, into: @later)
  end

  def untouched(_inv) = nil
  alias billed_wrong untouched
  alias nothing_due untouched
  def will_decline(inv) = @declining << inv[:invoice_id]
  def void(inv) = inv[:status] = "void"

  def key(inv, attempt)
    base = "bill:#{inv[:invoice_id]}:2026-12"
    @version == "2.14.3" ? base : "#{base}:a#{attempt}"
  end

  def request(inv, attempt, after: 0)
    @call += 1
    event(@at + after, "charge.request", version: @version, worker: "charge-worker-#{@call % 3 + 1}", call_id: "c#{@call}",
          invoice_id: inv[:invoice_id], idempotency_key: key(inv, attempt), amount_minor: inv[:billed_minor], currency: inv[:currency])
    @call
  end

  def respond(call, after, outcome, charge_id = nil)
    event(@at + after, "charge.response", { call_id: "c#{call}", outcome: outcome, charge_id: charge_id }.compact)
  end

  def timeout(inv, attempt) = respond(request(inv, attempt), 10, "timeout")

  def answered(inv, attempt, after: 0, id: nil)
    id ||= charge(inv, attempt, after: after)
    respond(request(inv, attempt, after: after), after + 1, "succeeded", id)
  end

  def charge(inv, attempt, after: 0, status: "succeeded", into: @charges)
    @charge += 1
    id = format("ch_%05d", 40_000 + @charge * 7)
    into << { charge_id: id, created_at: stamp(@at + after + 1), idempotency_key: key(inv, attempt), invoice_id: inv[:invoice_id],
              amount_minor: inv[:billed_minor], currency: inv[:currency], status: status, refunded_minor: 0 }
    id
  end

  def event(time, name, fields) = @log << [time, @log.size, { ts: stamp(time), event: name }.merge(fields)]
  def stamp(time) = time.utc.iso8601
  def pick(weights) = weights.flat_map { |value, n| [value] * n }.sample(random: @random)
  def csv(rows) = CSV.generate { |out| out << rows.first.keys and rows.each { |r| out << r.values } }

  def log
    lines = @log.sort_by { |time, n, _| [time, n] }.map { |_, _, line| JSON.generate(line) }
    "#{lines.join("\n")}\n{\"ts\":\"2026-12-01T03:12:0"
  end
end

if $PROGRAM_NAME == __FILE__
  Sample.new.files.each { |name, body| File.write(File.expand_path("../sample/#{name}", __dir__), body) }
end
