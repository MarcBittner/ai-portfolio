ActiveRecord::Schema[8.1].define(version: 1) do
  create_table :merge_requests, force: :cascade do |t|
    t.integer :iid, null: false, index: { unique: true }
    t.string :title, :author, :source_branch, :head_sha, null: false
    t.string :state, null: false, default: "opened"
  end

  create_table :jobs, force: :cascade do |t|
    t.references :merge_request, null: false, foreign_key: { on_delete: :cascade }
    t.string :stage, :name, :status, null: false
    t.string :detail
  end

  create_table :findings, force: :cascade do |t|
    t.references :merge_request, null: false, foreign_key: { on_delete: :cascade }
    t.string :fingerprint, :scanner, :severity, :title, :path, null: false
    t.integer :line, null: false
    t.text :code, :fixed_code, :advice, null: false
    t.text :dismissal_reason
  end

  create_table :target_findings, force: :cascade do |t|
    t.string :fingerprint, null: false, index: { unique: true }
  end

  create_table :approvals, force: :cascade do |t|
    t.references :merge_request, null: false, foreign_key: { on_delete: :cascade }
    t.string :role, :head_sha, null: false
    t.index [:merge_request_id, :role, :head_sha], unique: true
  end

  create_table :events, force: :cascade do |t|
    t.integer :iid, null: false
    t.string :actor, :message, null: false
    t.datetime :created_at, null: false
  end
end
