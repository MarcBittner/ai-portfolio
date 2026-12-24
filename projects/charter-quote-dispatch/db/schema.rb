ActiveRecord::Schema[8.1].define(version: 1) do
  enable_extension "btree_gist"

  create_table :workspaces, force: :cascade do |t|
    t.string :token, null: false, index: { unique: true }
    t.datetime :clock, null: false
    t.integer :ticks, null: false, default: 0
    t.timestamps
  end

  create_table :aircraft, force: :cascade do |t|
    t.references :workspace, null: false, foreign_key: { on_delete: :cascade }
    t.string :tail, null: false
    t.string :category, null: false
    t.string :base, null: false
  end

  create_table :quotes, force: :cascade do |t|
    t.references :workspace, null: false, foreign_key: { on_delete: :cascade }
    t.references :aircraft, null: false, foreign_key: { to_table: :aircraft, on_delete: :cascade }
    t.string :origin, null: false
    t.string :destination, null: false
    t.datetime :departs_at, null: false
    t.integer :passengers, null: false
    t.integer :price, null: false
    t.jsonb :plan, null: false
    t.string :status, null: false, default: "open"
    t.timestamps
  end

  create_table :flights, force: :cascade do |t|
    t.references :workspace, null: false, foreign_key: { on_delete: :cascade }
    t.references :aircraft, null: false, foreign_key: { to_table: :aircraft, on_delete: :cascade }
    t.references :quote, foreign_key: { on_delete: :nullify }
    t.string :kind, null: false
    t.string :origin, null: false
    t.string :destination, null: false
    t.datetime :departs_at, null: false
    t.datetime :arrives_at, null: false
    t.datetime :eta, null: false
    t.datetime :last_report_at
  end

  # The database, not the app, refuses two passenger legs on one tail inside the 45 minute turn.
  add_exclusion_constraint :flights,
    "aircraft_id WITH =, tsrange(departs_at, arrives_at + interval '45 minutes') WITH &&",
    where: "kind = 'passenger'", using: :gist, name: "flights_no_double_booking"

  create_table :position_reports, force: :cascade do |t|
    t.references :workspace, null: false, foreign_key: { on_delete: :cascade }
    t.references :flight, null: false, foreign_key: { on_delete: :cascade }
    t.string :message_id, null: false
    t.datetime :reported_at, null: false
    t.datetime :eta, null: false
    t.string :outcome, null: false
    t.index %i[workspace_id message_id outcome]
  end
end
