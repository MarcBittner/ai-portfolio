ActiveRecord::Schema[8.1].define(version: 1) do
  create_table :policies, force: true do |t|
    t.string :number, null: false
    t.string :holder, null: false
    t.string :state, null: false
    t.date :effective_on, null: false
    t.date :expires_on, null: false
    t.string :perils, null: false
    t.integer :deductible_cents, null: false
    t.integer :limit_cents, null: false
    t.index :number, unique: true
  end

  create_table :adjusters, force: true do |t|
    t.string :name, null: false
    t.string :licensed_states, null: false
    t.integer :authority_cents, null: false
    t.boolean :supervisor, null: false, default: false
    t.index :name, unique: true
  end

  create_table :loss_reports, force: true do |t|
    t.string :channel, null: false
    t.text :body, null: false
    t.string :status, null: false, default: "received"
    t.string :hold_reason
    t.references :claim
    t.index :status
  end

  create_table :claims, force: true do |t|
    t.string :number
    t.references :policy, null: false, foreign_key: true
    t.references :adjuster, null: false, foreign_key: true
    t.string :peril, null: false
    t.date :loss_on, null: false
    t.integer :estimate_cents, null: false
    t.integer :reserve_cents, null: false
    t.integer :paid_cents, null: false, default: 0
    t.index :number, unique: true
    t.index [:policy_id, :peril, :loss_on]
  end

  create_table :diaries, force: true do |t|
    t.references :claim, null: false, foreign_key: true
    t.string :task, null: false
    t.date :due_on, null: false
    t.boolean :done, null: false, default: false
  end

  create_table :payments, force: true do |t|
    t.references :claim, null: false, foreign_key: true
    t.integer :amount_cents, null: false
    t.string :payee, null: false
    t.string :status, null: false
    t.string :requested_by, null: false
    t.string :approved_by
    t.string :request_key, null: false
    t.index :request_key, unique: true
  end

  create_table :events, force: true do |t|
    t.references :claim
    t.string :message, null: false
    t.datetime :created_at, null: false
  end
end
