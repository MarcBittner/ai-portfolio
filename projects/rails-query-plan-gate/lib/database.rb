require "active_record"
require "fileutils"
require "etc"

module Database
  SOCKET = "/tmp"
  NAME = "fleet"
  VERSION = "1"

  module_function

  def boot!
    start_server unless ENV["DATABASE_URL"]
    connect("postgres")
    conn = ActiveRecord::Base.connection
    exists = conn.select_value("SELECT 1 FROM pg_database WHERE datname = '#{NAME}'")
    conn.execute("CREATE DATABASE #{NAME}") unless exists
    connect(NAME)
    seed! unless seeded?
  end

  def start_server
    dir = ENV.fetch("PGDATA_DIR", "/tmp/pg")
    bin = ENV.fetch("PG_BIN") { Dir["/usr/lib/postgresql/*/bin"].max }
    return if system("#{bin}/pg_isready", "-q", "-h", SOCKET)

    unless File.exist?(File.join(dir, "PG_VERSION"))
      FileUtils.mkdir_p(dir, mode: 0o700)
      system("#{bin}/initdb", "-D", dir, "-A", "trust", "-U", "gate", "-E", "UTF8", exception: true, out: File::NULL)
    end
    # A killed container leaves this behind and pg_ctl then refuses to start.
    FileUtils.rm_f(File.join(dir, "postmaster.pid"))
    # Parallel workers, JIT and autovacuum off so the same query gives the same plan every run.
    opts = "-k #{SOCKET} -c listen_addresses='' -c shared_buffers=64MB -c max_parallel_workers_per_gather=0 " \
           "-c jit=off -c autovacuum=off -c max_wal_size=128MB"
    system("#{bin}/pg_ctl", "-D", dir, "-l", "#{SOCKET}/pg.log", "-w", "-o", opts, "start", exception: true, out: File::NULL)
  end

  def connect(db)
    config = if ENV["DATABASE_URL"]
      uri = URI.parse(ENV["DATABASE_URL"])
      uri.path = "/#{db}"
      { url: uri.to_s }
    else
      { adapter: "postgresql", host: SOCKET, username: "gate", database: db }
    end
    # Literal values in the logged SQL, so each captured statement can be EXPLAINed as it ran.
    ActiveRecord::Base.establish_connection(config.merge(prepared_statements: false, pool: 2))
  end

  def seeded?
    conn = ActiveRecord::Base.connection
    conn.table_exists?("seed_version") && conn.select_value("SELECT v FROM seed_version") == VERSION
  end

  def seed!
    conn = ActiveRecord::Base.connection
    conn.execute(File.read(File.join(__dir__, "seed.sql")))
    conn.execute("CREATE TABLE seed_version (v text)")
    conn.execute("INSERT INTO seed_version VALUES ('#{VERSION}')")
    conn.execute("ANALYZE")
  end
end
