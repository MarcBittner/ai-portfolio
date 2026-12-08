class CreateFeedTables < ActiveRecord::Migration[8.1]
  def change
    create_table :imports do |t|
      t.string :sample_key, null: false
      t.string :supplier, null: false
      t.string :state, null: false, default: "proposed"
      t.text :mapping_json, null: false
      t.text :mapping_sources_json, null: false
      t.string :model_tier
      t.string :model_label
      t.text :model_note
      t.integer :rows_total, default: 0
      t.integer :rows_ok, default: 0
      t.integer :rows_rejected, default: 0
      t.integer :rows_skipped, default: 0
      t.integer :control_total_cents
      t.integer :accepted_total_cents
      t.integer :rejected_total_cents
      t.string :currency
      t.text :finance_note
      t.string :finance_note_source
      t.timestamps
    end

    create_table :bookings do |t|
      t.references :import, null: false, foreign_key: true
      t.string :supplier, null: false
      t.string :ref, null: false
      t.string :traveler
      t.date :start_on, null: false
      t.integer :gross_cents, null: false
      t.integer :commission_cents, null: false
      t.string :currency, null: false
      t.timestamps
    end
    add_index :bookings, [:supplier, :ref], unique: true

    create_table :import_rejects do |t|
      t.references :import, null: false, foreign_key: true
      t.integer :row_number, null: false
      t.string :reason, null: false
      t.text :raw
    end

    create_table :ops_events do |t|
      t.string :kind, null: false
      t.string :message, null: false
      t.text :detail
      t.timestamps
    end
  end
end
