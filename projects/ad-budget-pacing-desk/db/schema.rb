ActiveRecord::Schema[8.1].define(version: 1) do
  enable_extension "pg_catalog.plpgsql"

  create_table "campaigns", force: :cascade do |t|
    t.string "name", null: false
    t.string "advertiser", null: false
    t.bigint "daily_budget_micros", null: false
    t.bigint "price_micros", null: false
    t.integer "frequency_cap", null: false
    t.string "pacing", null: false, default: "even"
    t.boolean "paused", null: false, default: false
    t.check_constraint "daily_budget_micros >= 0 AND price_micros > 0 AND frequency_cap > 0"
  end

  create_table "impressions", force: :cascade do |t|
    t.string "event_id", null: false
    t.bigint "campaign_id", null: false
    t.string "viewer", null: false
    t.bigint "price_micros", null: false
    t.boolean "rolled_up", null: false, default: false
    t.datetime "created_at", null: false
    t.index ["event_id"], unique: true
    t.index ["campaign_id", "viewer"]
    t.index ["id"], where: "NOT rolled_up", name: "index_impressions_pending"
  end

  create_table "spend_totals", force: :cascade do |t|
    t.bigint "campaign_id", null: false
    t.bigint "impressions", null: false, default: 0
    t.bigint "spend_micros", null: false, default: 0
    t.index ["campaign_id"], unique: true
  end

  add_foreign_key "impressions", "campaigns", on_delete: :cascade
  add_foreign_key "spend_totals", "campaigns", on_delete: :cascade
end
