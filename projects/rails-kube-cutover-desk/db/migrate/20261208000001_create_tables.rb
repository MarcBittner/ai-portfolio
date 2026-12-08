class CreateTables < ActiveRecord::Migration[8.1]
  def change
    create_table :ops_events do |t|
      t.string :kind, null: false
      t.string :detail, null: false
      t.datetime :created_at, null: false
    end
    create_table :ledger_entries do |t|
      t.string :run_id, null: false
      t.integer :payment_no, null: false
      t.integer :cents, null: false
      t.string :idempotency_key
    end
    add_index :ledger_entries, :idempotency_key, unique: true
    add_index :ledger_entries, :run_id
  end
end
