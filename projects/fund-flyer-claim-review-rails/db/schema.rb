ActiveRecord::Schema[8.1].define(version: 2026_12_11_000001) do
  create_table "reviews", id: :string, force: :cascade do |t|
    t.string "title", null: false
    t.string "status", null: false, default: "in review"
    t.json "claims", null: false
    t.json "audit", null: false
    t.text "final_text"
    t.datetime "created_at", null: false
    t.index ["created_at"]
  end
end
