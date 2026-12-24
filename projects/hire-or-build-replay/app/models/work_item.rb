class WorkItem < ActiveRecord::Base
  serialize :facts, coder: JSON

  # The visitor's log lives in a temporary table that shadows the sample one, so the same
  # queries run on both and nothing the visitor sent reaches the database file.
  def self.with_log(rows)
    return yield if rows.nil?

    connection_pool.with_connection do |db|
      db.execute("CREATE TEMP TABLE work_items (id INTEGER PRIMARY KEY, team TEXT, week INTEGER, kind TEXT, minutes INTEGER, message TEXT, facts TEXT, outcome TEXT)")
      begin
        rows.each_slice(500) { |slice| insert_all(slice) }
        yield
      ensure
        db.execute("DROP TABLE temp.work_items")
      end
    end
  end
end
