# This file is auto-generated from the current state of the database. Instead
# of editing this file, please use the migrations feature of Active Record to
# incrementally modify your database, and then regenerate this schema definition.
#
# This file is the source Rails uses to define your schema when running `bin/rails
# db:schema:load`. When creating a new database, `bin/rails db:schema:load` tends to
# be faster and is potentially less error prone than running all of your
# migrations from scratch. Old migrations may fail to apply correctly if those
# migrations use external dependencies or application code.
#
# It's strongly recommended that you check this file into your version control system.

ActiveRecord::Schema[8.1].define(version: 2026_12_08_000001) do
  create_table "bookings", force: :cascade do |t|
    t.integer "import_id", null: false
    t.string "supplier", null: false
    t.string "ref", null: false
    t.string "traveler"
    t.date "start_on", null: false
    t.integer "gross_cents", null: false
    t.integer "commission_cents", null: false
    t.string "currency", null: false
    t.datetime "created_at", null: false
    t.datetime "updated_at", null: false
    t.index ["import_id"], name: "index_bookings_on_import_id"
    t.index ["supplier", "ref"], name: "index_bookings_on_supplier_and_ref", unique: true
  end

  create_table "import_rejects", force: :cascade do |t|
    t.integer "import_id", null: false
    t.integer "row_number", null: false
    t.string "reason", null: false
    t.text "raw"
    t.index ["import_id"], name: "index_import_rejects_on_import_id"
  end

  create_table "imports", force: :cascade do |t|
    t.string "sample_key", null: false
    t.string "supplier", null: false
    t.string "state", default: "proposed", null: false
    t.text "mapping_json", null: false
    t.text "mapping_sources_json", null: false
    t.string "model_tier"
    t.string "model_label"
    t.text "model_note"
    t.integer "rows_total", default: 0
    t.integer "rows_ok", default: 0
    t.integer "rows_rejected", default: 0
    t.integer "rows_skipped", default: 0
    t.integer "control_total_cents"
    t.integer "accepted_total_cents"
    t.integer "rejected_total_cents"
    t.string "currency"
    t.text "finance_note"
    t.string "finance_note_source"
    t.datetime "created_at", null: false
    t.datetime "updated_at", null: false
  end

  create_table "ops_events", force: :cascade do |t|
    t.string "kind", null: false
    t.string "message", null: false
    t.text "detail"
    t.datetime "created_at", null: false
    t.datetime "updated_at", null: false
  end

  add_foreign_key "bookings", "imports"
  add_foreign_key "import_rejects", "imports"
end
