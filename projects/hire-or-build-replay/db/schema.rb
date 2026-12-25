ActiveRecord::Schema[8.1].define(version: 1) do
  create_table "work_items", force: :cascade do |t|
    t.string "team", null: false
    t.integer "week", null: false
    t.string "kind", null: false
    t.integer "minutes", null: false
    t.text "message"
    t.text "facts"
    t.string "outcome"
    t.index ["team", "week"], name: "index_work_items_on_team_and_week"
  end
end
