ActiveRecord::Schema[8.1].define(version: 1) do
  create_table :submissions, force: true do |t|
    t.string :business_name, null: false
    t.text :description, null: false
    t.string :state, null: false
    t.integer :annual_revenue, null: false
    t.integer :years_in_business, null: false
    t.integer :prior_claims, null: false, default: 0
    t.string :class_code
    t.string :status, null: false
    t.json :insight, null: false, default: {}
    t.json :trace, null: false, default: []
    t.timestamps
  end

  create_table :quotes, force: true do |t|
    t.references :submission, null: false
    t.string :carrier, null: false
    t.integer :premium_cents
    t.string :decline_reason
    t.json :breakdown, null: false, default: []
    t.string :guidance_id
    t.date :expires_on
    t.timestamps
  end

  create_table :policies, force: true do |t|
    t.references :submission, null: false, index: { unique: true }
    t.references :quote, null: false
    t.string :number, null: false
    t.string :idempotency_key, null: false, index: { unique: true }
    t.timestamps
  end
end
