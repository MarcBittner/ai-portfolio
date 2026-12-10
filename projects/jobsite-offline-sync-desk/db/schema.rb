ActiveRecord::Schema[8.1].define(version: 1) do
  create_table :tasks, force: true do |t|
    t.string :uid, null: false
    t.string :sheet, null: false
    t.string :title, null: false
    t.string :status, null: false, default: "open"
    t.string :assignee
    t.string :priority
    t.string :note
    t.boolean :deleted, null: false, default: false
    t.json :field_seqs, null: false, default: {}
    t.integer :seq, null: false, default: 0
    t.index :uid, unique: true
    t.index :seq
  end

  create_table :changes, force: true do |t|
    t.string :op_id, null: false
    t.string :task_uid, null: false
    t.string :device, null: false
    t.string :api_version, null: false
    t.integer :base_seq, null: false
    t.json :fields, null: false
    t.string :outcome, null: false
    t.string :detail, null: false
    t.index :op_id, unique: true
    t.index :task_uid
  end

  create_table :conflicts, force: true do |t|
    t.references :change, null: false
    t.string :task_uid, null: false
    t.string :field, null: false
    t.string :server_value
    t.string :device_value
    t.string :resolution
  end

  create_table :devices, force: true do |t|
    t.string :key, null: false
    t.string :name, null: false
    t.string :api_version, null: false
    t.boolean :online, null: false, default: true
    t.integer :cursor, null: false, default: 0
    t.json :outbox, null: false, default: []
    t.index :key, unique: true
  end

  create_table :events, force: true do |t|
    t.string :text, null: false
  end
end
