ActiveRecord::Schema[8.1].define(version: 2026_12_08_000001) do
  create_table "ledger_entries", force: :cascade do |t|
    t.string "run_id", null: false
    t.integer "payment_no", null: false
    t.integer "cents", null: false
    t.string "idempotency_key"
    t.index ["idempotency_key"], name: "index_ledger_entries_on_idempotency_key", unique: true
    t.index ["run_id"], name: "index_ledger_entries_on_run_id"
  end

  create_table "ops_events", force: :cascade do |t|
    t.string "kind", null: false
    t.string "detail", null: false
    t.datetime "created_at", null: false
  end
end
