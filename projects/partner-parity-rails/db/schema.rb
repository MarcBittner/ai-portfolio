ActiveRecord::Schema[8.1].define(version: 1) do
  create_table :products, force: true do |t|
    t.string :sku, null: false, index: { unique: true }
    t.string :title, null: false
    t.integer :price_cents, null: false
    t.string :currency, null: false
    t.integer :version, null: false, default: 0
  end

  create_table :stock_items, force: true do |t|
    t.string :sku, null: false, index: { unique: true }
    t.integer :on_hand, null: false, default: 0
    t.integer :reserved, null: false, default: 0
    t.integer :version, null: false, default: 0
  end

  create_table :orders, force: true do |t|
    t.string :number, null: false, index: { unique: true }
    t.string :sku, null: false, index: true
    t.integer :quantity, null: false
    t.string :state, null: false, default: "placed"
    t.integer :charged_cents, null: false, default: 0
    t.integer :version, null: false, default: 0
    t.integer :fulfillment_version, null: false, default: 0
  end

  create_table :partner_records, force: true do |t|
    t.string :partner, null: false
    t.string :kind, null: false
    t.string :key, null: false
    t.jsonb :data, null: false
    t.integer :version, null: false, default: 1
    t.index %i[partner kind key], unique: true
  end

  create_table :partner_events, force: true do |t|
    t.string :partner, null: false
    t.string :kind, null: false
    t.string :key, null: false
    t.jsonb :data, null: false
    t.integer :version, null: false
    t.boolean :pushed, null: false, default: false
  end

  create_table :inbox_events, force: true do |t|
    t.string :partner, null: false
    t.string :event_id, null: false
    t.string :kind, null: false
    t.string :key, null: false
    t.integer :version, null: false
    t.jsonb :data, null: false
    t.string :result, null: false, default: "queued"
    t.index %i[partner event_id], unique: true
  end

  create_table :cursors, force: true do |t|
    t.string :partner, null: false, index: { unique: true }
    t.bigint :position, null: false, default: 0
    t.boolean :running, null: false, default: false
  end

  create_table :outbound_messages, force: true do |t|
    t.string :partner, null: false
    t.string :sku, null: false
    t.string :state, null: false, default: "pending"
    t.integer :attempts, null: false, default: 0
    t.jsonb :body
  end

  create_table :journal_entries, force: true do |t|
    t.string :source, null: false
    t.string :message, null: false
  end

  create_table :switches, force: true do |t|
    t.string :name, null: false, index: { unique: true }
    t.boolean :on, null: false, default: false
  end
end
