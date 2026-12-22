ActiveRecord::Schema[8.1].define(version: 1) do
  create_table :campaigns, force: :cascade do |t|
    t.string :name, null: false
    t.string :slug, null: false, index: { unique: true }
    t.string :appeal, null: false
    t.integer :goal_cents, null: false
    t.integer :suggested_cents, array: true, null: false, default: []
  end

  create_table :supporters, force: :cascade do |t|
    t.string :name, null: false
    t.string :email, null: false, index: { unique: true }
  end

  create_table :recurring_plans, force: :cascade do |t|
    t.references :supporter, null: false, foreign_key: true
    t.references :campaign, null: false, foreign_key: true
    t.string :cadence, null: false
    t.integer :amount_cents, null: false
    t.boolean :cover_fee, null: false, default: false
    t.string :status, null: false, default: "active"
    t.date :next_charge_on, null: false
    t.string :token, null: false, index: { unique: true }
    t.index %i[supporter_id campaign_id cadence], unique: true, where: "status = 'active'", name: "one_active_plan"
  end

  create_table :donations, force: :cascade do |t|
    t.references :campaign, null: false, foreign_key: true
    t.references :supporter, null: false, foreign_key: true
    t.references :recurring_plan, foreign_key: true
    t.integer :amount_cents, null: false
    t.integer :fee_cents, null: false
    t.integer :total_cents, null: false
    t.string :status, null: false
    t.string :idempotency_key, null: false, index: { unique: true }
    t.string :request_digest, null: false
    t.datetime :created_at, null: false
    t.check_constraint "amount_cents >= 100 AND total_cents = amount_cents + fee_cents", name: "amounts_add_up"
  end
end
