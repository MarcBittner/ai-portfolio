ActiveRecord::Schema[8.1].define(version: 1) do
  create_table :rooms, force: :cascade do |t|
    t.string :examiner_token, null: false
    t.string :reporter_token, null: false
    t.string :witness_token, null: false
    t.bigint :presented_exhibit_id
    t.integer :presented_page, null: false, default: 1
    t.datetime :created_at, null: false
    t.index :examiner_token, unique: true
    t.index :reporter_token, unique: true
    t.index :witness_token, unique: true
  end

  create_table :exhibits, force: :cascade do |t|
    t.references :room, null: false, foreign_key: { on_delete: :cascade }
    t.string :title, null: false
    t.string :source, null: false
    t.text :pages, array: true, null: false
    t.integer :number
    t.datetime :marked_at
    t.index [ :room_id, :number ], unique: true
    t.check_constraint "number IS NULL OR number > 0"
    t.check_constraint "(number IS NULL) = (marked_at IS NULL)"
  end

  create_table :events, force: :cascade do |t|
    t.references :room, null: false, foreign_key: { on_delete: :cascade }
    t.references :exhibit, null: false, foreign_key: { on_delete: :cascade }
    t.string :seat, null: false
    t.string :action, null: false
    t.integer :page
    t.datetime :created_at, null: false
  end

  create_table :production_pages, force: :cascade do |t|
    t.string :bates, null: false
    t.string :custodian, null: false
    t.text :body, null: false
    t.virtual :words, type: :tsvector, as: "to_tsvector('english'::regconfig, body)", stored: true
    t.index :bates, unique: true
    t.index :words, using: :gin
  end

  execute <<~SQL
    CREATE OR REPLACE FUNCTION refuse_change() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      RAISE EXCEPTION '% is fixed once recorded', TG_TABLE_NAME USING ERRCODE = 'check_violation';
    END $$;
    CREATE TRIGGER events_fixed BEFORE UPDATE ON events FOR EACH ROW EXECUTE FUNCTION refuse_change();
    CREATE TRIGGER stickers_fixed BEFORE UPDATE OF number, marked_at ON exhibits
      FOR EACH ROW WHEN (OLD.number IS NOT NULL) EXECUTE FUNCTION refuse_change();
  SQL
end
