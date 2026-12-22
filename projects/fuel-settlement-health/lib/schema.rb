module Schema
  STOPS = ["Cedar Ridge Travel Plaza", "Exit 41 Truck Stop", "Prairie Junction Fuel", "Red Mesa Travel Center", "Harbor Road Diesel"].freeze

  def self.prepare!(rows: Integer(ENV.fetch("SEED_ROWS", "200000")))
    conn = ActiveRecord::Base.connection
    conn.execute(<<~SQL)
      DROP TABLE IF EXISTS ledger_entries, job_failures, settlement_runs, fuel_purchases, carriers;
      CREATE TABLE carriers (id bigserial PRIMARY KEY, name text NOT NULL, balance_cents bigint NOT NULL);
      CREATE TABLE fuel_purchases (id bigserial PRIMARY KEY, carrier_id bigint NOT NULL, truck_stop text NOT NULL,
        gallons numeric(8,1) NOT NULL, total_cents integer NOT NULL, status text NOT NULL, purchased_at timestamptz NOT NULL);
      CREATE TABLE settlement_runs (id bigserial PRIMARY KEY, kind text NOT NULL, size integer NOT NULL, done integer NOT NULL DEFAULT 0);
      CREATE TABLE ledger_entries (id bigserial PRIMARY KEY, fuel_purchase_id bigint NOT NULL, run_id bigint NOT NULL,
        amount_cents integer NOT NULL, idempotency_key text);
      CREATE UNIQUE INDEX ON ledger_entries (idempotency_key);
      CREATE INDEX ON ledger_entries (run_id, fuel_purchase_id);
      CREATE TABLE job_failures (id bigserial PRIMARY KEY, job_class text NOT NULL, error_class text NOT NULL,
        message text NOT NULL, created_at timestamptz NOT NULL);
      INSERT INTO carriers (name, balance_cents)
        SELECT 'Carrier ' || lpad(g::text, 2, '0'), 5000000 FROM generate_series(1, 40) g;
    SQL
    names = STOPS.map { |s| conn.quote(s) }.join(",")
    conn.execute(<<~SQL)
      INSERT INTO fuel_purchases (carrier_id, truck_stop, gallons, total_cents, status, purchased_at)
        SELECT 1 + (g * 7919) % 40, (ARRAY[#{names}])[1 + g % #{STOPS.size}], 60 + g % 140, (60 + g % 140) * 389,
               'settled', now() - ((#{rows.to_i} - g) * interval '40 seconds')
        FROM generate_series(1, #{rows.to_i}) g;
    SQL
    replenish!
    conn.execute("ANALYZE")
    seed_history!
  end

  def self.replenish!
    ActiveRecord::Base.connection.execute(<<~SQL)
      INSERT INTO fuel_purchases (carrier_id, truck_stop, gallons, total_cents, status, purchased_at)
        SELECT 1 + g % 40, 'Exit 41 Truck Stop', 80 + g % 90, (80 + g % 90) * 389, 'pending', now() FROM generate_series(1, 200) g;
    SQL
  end

  def self.seed_history!
    run, ids = SettlementRun.create_for!("old")
    ids.each do |id|
      2.times do |attempt|
        SettleOldJob.new.perform(id, run.id, attempt)
        break
      rescue CardNetworkTimeout => e
        JobFailure.record!("SettleOldJob", e, at: 1.day.ago + id % 3600)
      end
    end
    [["PayoutTruckStopJob", ActiveRecord::LockWaitTimeout, "lock wait timeout on carrier 12", 9],
     ["SendReceiptJob", ActiveRecord::RecordNotFound, "Couldn't find FuelPurchase with id=88123", 4]].each do |job, klass, text, count|
      count.times { |i| JobFailure.record!(job, klass.new(text), at: (i + 1).hours.ago) }
    end
  end
end
