require "sqlite3"

module MoveRecovery
  # The platform's own record of the move. Every line is on disk before the next action starts.
  class Journal
    attr_accessor :pending_volume

    def initialize(file)
      @db = SQLite3::Database.new(file)
      @db.busy_timeout = 2000
      @db.execute("PRAGMA synchronous = FULL")
      @db.execute("CREATE TABLE IF NOT EXISTS steps (name TEXT PRIMARY KEY, state TEXT NOT NULL)")
      @db.execute("CREATE TABLE IF NOT EXISTS facts (name TEXT PRIMARY KEY, value TEXT NOT NULL)")
    end

    def state(step) = @db.get_first_value("SELECT state FROM steps WHERE name = ?", [step]) || "not started"
    def volume = fact("volume")
    def closed = fact("closed")
    def start(step) = write(step, "started")
    def close(how) = keep("closed", how)

    def disconnect = @db.close

    def done(step)
      @db.transaction do
        keep("volume", @pending_volume) if @pending_volume
        write(step, "done")
      end
    end

    private

    def fact(name) = @db.get_first_value("SELECT value FROM facts WHERE name = ?", [name])
    def write(step, state) = @db.execute("INSERT OR REPLACE INTO steps VALUES (?, ?)", [step, state])
    def keep(name, value) = @db.execute("INSERT OR REPLACE INTO facts VALUES (?, ?)", [name, value])
  end
end
