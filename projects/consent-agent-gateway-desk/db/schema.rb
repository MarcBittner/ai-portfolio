ActiveRecord::Schema[8.1].define(version: 2026_12_20_000001) do
  create_table "ops_events", force: :cascade do |t|
    t.string "kind", null: false
    t.string "agent"
    t.string "detail", null: false
    t.datetime "created_at", null: false
    t.index ["agent", "created_at"]
  end

  create_table "config_versions", force: :cascade do |t|
    t.string "tenant", null: false
    t.integer "number", null: false
    t.string "status", null: false
    t.text "body", null: false
    t.string "note", null: false, default: ""
    t.string "author", null: false
    t.datetime "created_at", null: false
    t.index ["tenant", "number"], unique: true
  end

  create_table "subjects", force: :cascade do |t|
    t.string "tenant", null: false
    t.string "ref", null: false
    t.string "email", null: false
    t.string "region", null: false
    t.boolean "analytics", null: false
    t.boolean "advertising", null: false
    t.boolean "deleted", null: false, default: false
    t.index ["tenant", "ref"], unique: true
  end
end
