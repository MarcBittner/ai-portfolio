ActiveRecord::Schema[8.1].define(version: 2026_12_15_000001) do
  enable_extension "plpgsql"

  create_table "cohorts", force: :cascade do |t|
    t.string "key", null: false
    t.string "name", null: false
    t.integer "min_age", null: false
    t.integer "max_age", null: false
    t.integer "seats", null: false
    t.integer "monthly_cents", null: false
    t.index ["key"], unique: true
  end

  create_table "families", force: :cascade do |t|
    t.string "name", null: false
    t.string "email", null: false
    t.datetime "created_at", null: false
    t.datetime "updated_at", null: false
  end

  create_table "students", force: :cascade do |t|
    t.bigint "family_id", null: false
    t.string "name", null: false
    t.date "birth_date", null: false
    t.datetime "created_at", null: false
    t.datetime "updated_at", null: false
    t.index ["family_id"]
  end

  create_table "enrollments", force: :cascade do |t|
    t.bigint "student_id", null: false
    t.bigint "cohort_id", null: false
    t.string "term", null: false
    t.string "status", null: false, default: "in review"
    t.boolean "docs_received", null: false, default: false
    t.jsonb "waivers", null: false, default: {}
    t.string "decided_by"
    t.datetime "created_at", null: false
    t.datetime "updated_at", null: false
    t.index ["cohort_id", "status"]
    t.index ["student_id", "term"], unique: true
  end

  create_table "attendance_records", force: :cascade do |t|
    t.bigint "student_id", null: false
    t.date "day", null: false
    t.string "status", null: false
    t.datetime "created_at", null: false
    t.datetime "updated_at", null: false
    t.index ["student_id", "day"], unique: true
  end

  create_table "attendance_notes", force: :cascade do |t|
    t.bigint "student_id", null: false
    t.date "week", null: false
    t.text "body", null: false
    t.string "source", null: false
    t.datetime "created_at", null: false
    t.datetime "updated_at", null: false
    t.index ["student_id", "week"], unique: true
  end

  create_table "ledger_entries", force: :cascade do |t|
    t.bigint "family_id", null: false
    t.string "kind", null: false
    t.integer "amount_cents", null: false
    t.string "memo", null: false
    t.string "idempotency_key", null: false
    t.datetime "created_at", null: false
    t.index ["family_id"]
    t.index ["idempotency_key"], unique: true
  end

  create_table "waitlist_entries", force: :cascade do |t|
    t.bigint "enrollment_id", null: false
    t.bigint "cohort_id", null: false
    t.string "status", null: false, default: "waiting"
    t.datetime "promoted_at"
    t.text "notice_body", null: false, default: ""
    t.string "notice_source", null: false, default: "template"
    t.datetime "notice_sent_at"
    t.datetime "created_at", null: false
    t.datetime "updated_at", null: false
    t.index ["enrollment_id"], unique: true
    t.index ["cohort_id", "status"]
  end

  create_table "audit_events", force: :cascade do |t|
    t.string "subject", null: false
    t.string "actor", null: false
    t.string "action", null: false
    t.text "detail", null: false, default: ""
    t.string "prev_digest", null: false
    t.string "digest", null: false
    t.datetime "created_at", null: false
  end

  add_foreign_key "students", "families"
  add_foreign_key "enrollments", "students"
  add_foreign_key "enrollments", "cohorts"
  add_foreign_key "waitlist_entries", "enrollments"
  add_foreign_key "waitlist_entries", "cohorts"
  add_foreign_key "attendance_records", "students"
  add_foreign_key "attendance_notes", "students"
  add_foreign_key "ledger_entries", "families"
end
