ActiveRecord::Schema[8.1].define(version: 1) do
  create_table :marinas, force: :cascade do |t|
    t.string :name, null: false
    t.string :region, null: false
    t.string :country, null: false
    t.string :currency, null: false
    t.integer :rate_per_foot_night, null: false
    t.integer :tax_bps, null: false
  end

  create_table :reservations, force: :cascade do |t|
    t.references :marina, null: false, foreign_key: true
    t.string :reference, null: false, index: { unique: true }
    t.date :arrives_on, null: false
    t.integer :nights, null: false
    t.integer :length_ft, null: false
    # What the ledger says happened, in minor units. The replay never rewrites these.
    t.integer :dock, null: false
    t.integer :discount, null: false
    t.integer :tax, null: false
    t.integer :boater_total, null: false
    t.integer :platform_fee, null: false
    t.integer :marina_payout, null: false
  end

  create_table :gate_runs, force: :cascade do |t|
    t.string :change_key, null: false
    t.boolean :passed, null: false
    t.jsonb :result, null: false
    t.datetime :shipped_at
    t.datetime :created_at, null: false
  end
end
