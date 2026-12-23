ActiveRecord::Schema[8.1].define(version: 2026_12_23_000000) do
  create_table "applications", force: :cascade do |t|
    t.string "receipt_number", null: false
    t.string "status", null: false, default: "draft"
    t.jsonb "answers", null: false, default: {}
    t.jsonb "evidence_request"
    t.integer "lock_version", null: false, default: 0
    t.datetime "submitted_at"
    t.timestamps
    t.index ["receipt_number"], unique: true
    t.check_constraint "status IN ('draft','submitted','evidence_requested','approved')", name: "applications_status"
  end

  create_table "audit_events", force: :cascade do |t|
    t.references "application", null: false, foreign_key: true
    t.string "actor", null: false
    t.string "action", null: false
    t.string "detail", null: false, default: ""
    t.datetime "created_at", null: false
  end

  create_table "field_errors", force: :cascade do |t|
    t.string "step", null: false
    t.string "field", null: false
    t.datetime "created_at", null: false
  end
end
