ActiveRecord::Schema[8.1].define(version: 1) do
  create_table :desks, force: :cascade do |t|
    t.string :token, null: false, index: { unique: true }
    t.string :erp_mode, null: false, default: "ok"
    t.integer :model_calls, null: false, default: 0
    t.datetime :created_at, null: false
  end

  create_table :invoices, force: :cascade do |t|
    t.references :desk, null: false, foreign_key: { on_delete: :cascade }
    t.string :number, null: false
    t.string :customer, null: false
    t.string :job_name, null: false
    t.bigint :amount_cents, null: false
    t.bigint :open_cents, null: false
    t.date :issued_on, null: false
    t.index [:desk_id, :number], unique: true
    t.check_constraint "open_cents >= 0 AND open_cents <= amount_cents", name: "open_within_amount"
  end

  create_table :payments, force: :cascade do |t|
    t.references :desk, null: false, foreign_key: { on_delete: :cascade }
    t.string :bank_trace, null: false
    t.string :customer, null: false
    t.string :channel, null: false
    t.bigint :amount_cents, null: false
    t.text :remittance, null: false
    t.date :received_on, null: false
    t.string :status, null: false, default: "new"
    t.jsonb :proposal
    t.text :note
    t.check_constraint "amount_cents > 0", name: "positive_amount"
  end

  create_table :ledger_entries, force: :cascade do |t|
    t.references :desk, null: false, foreign_key: { on_delete: :cascade }
    t.references :payment, null: false, foreign_key: { on_delete: :cascade }
    t.references :invoice, foreign_key: { on_delete: :cascade }
    t.string :account, null: false
    t.bigint :debit_cents, null: false, default: 0
    t.bigint :credit_cents, null: false, default: 0
    t.check_constraint "(debit_cents > 0) <> (credit_cents > 0) AND debit_cents >= 0 AND credit_cents >= 0", name: "one_side"
  end

  create_table :idempotency_keys, force: :cascade do |t|
    t.references :desk, null: false, foreign_key: { on_delete: :cascade }
    t.string :key, null: false
    t.string :fingerprint, null: false
    t.jsonb :response, null: false
    t.index [:desk_id, :key], unique: true
  end

  create_table :erp_syncs, force: :cascade do |t|
    t.references :desk, null: false, foreign_key: { on_delete: :cascade }
    t.references :payment, null: false, foreign_key: { on_delete: :cascade }, index: { unique: true }
    t.string :state, null: false, default: "queued"
    t.integer :attempts, null: false, default: 0
    t.string :last_error
    t.string :erp_ref
  end

  # The stand-in ERP's own table: the app reads and writes it only through SimulatedErp.
  create_table :erp_receipts, force: :cascade do |t|
    t.references :desk, null: false, foreign_key: { on_delete: :cascade }
    t.string :external_id, null: false
    t.bigint :amount_cents, null: false
    t.index [:desk_id, :external_id], unique: true
  end

  create_table :audit_events, force: :cascade do |t|
    t.references :desk, null: false, foreign_key: { on_delete: :cascade }
    t.references :payment, foreign_key: { on_delete: :cascade }
    t.string :actor, null: false
    t.string :message, null: false
    t.datetime :created_at, null: false
  end
end
