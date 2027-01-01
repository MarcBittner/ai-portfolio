require "fileutils"
require "open3"
require "pg"
require "move_recovery/steps"

module MoveRecovery
  # Real PostgreSQL servers in one folder. A volume is a folder with a tag file, the address is a symlink
  # to a server's socket folder, and every start, stop, copy and promotion is PostgreSQL's own command.
  class RealMachine
    PG_BIN = ENV.fetch("PG_BIN", "/usr/lib/postgresql/15/bin")
    DATABASE = "customer".freeze
    OPERATION = "op-4187".freeze

    def initialize(root, note: ->(_, _) {})
      @root, @note = root, note
    end

    def self.build(root, template)
      %w[vol run log].each { |d| FileUtils.mkdir_p(File.join(root, d)) }
      FileUtils.cp_r(template, File.join(root, "vol", "vol-old"), preserve: true)
      FileUtils.mkdir_p(File.join(root, "run", "vol-old"))
      machine = new(root)
      machine.point("vol-old")
      machine.start("vol-old")
      machine
    end

    def new_volumes
      Dir.glob(path("vol", "*.tag")).select { |f| File.read(f) == OPERATION }.map { |f| File.basename(f, ".tag") }.sort
    end

    def volume?(id) = File.directory?(path("vol", id))
    def endpoint = File.basename(File.readlink(path("address")))
    def address = path("address")
    def socket(id) = path("run", id)

    def data(id)
      files = Dir.children(path("vol", id))
      return "none" if files.empty?

      # pg_basebackup gives the manifest its final name last, so a copy without one was cut short.
      id == "vol-old" || files.include?("backup_manifest") ? "complete" : "partial"
    end

    def server(id)
      return "none" unless postmaster(id)

      File.exist?(path("vol", id, "standby.signal")) ? "standby" : "primary"
    end

    def log_end
      return ask("vol-old", "SELECT pg_current_wal_lsn()") if postmaster("vol-old")

      control("vol-old", "Latest checkpoint location")
    end

    def log_received(id)
      return nil unless data(id) == "complete"

      history = Dir.glob(path("vol", id, "pg_wal", "*.history")).max
      return File.readlines(history).last.split("\t")[1] if history
      return ask(id, "SELECT coalesce(pg_last_wal_receive_lsn(), pg_last_wal_replay_lsn())") if postmaster(id)

      control(id, "Minimum recovery ending location")
    end

    # PostgreSQL's own counters, so no customer table is read. They can lag by about a second.
    def customer_rows(id)
      return 0 if data(id) != "complete" || server(id) == "standby"
      return (Dir.glob(path("vol", id, "pg_wal", "*.history")).any? ? nil : 0) if server(id) == "none"

      ask(id, "SELECT tup_inserted + tup_updated + tup_deleted FROM pg_stat_database WHERE datname = '#{DATABASE}'").to_i
    end

    def create_volume
      number = Dir.glob(path("vol", "vol-new-*.tag")).size + 1
      id = "vol-new-#{number}"
      FileUtils.mkdir_p([path("vol", id), socket(id)], mode: 0o700)
      File.write(path("vol", "#{id}.tag"), OPERATION)
      @note.call("create volume #{id}, tag #{OPERATION}", nil)
      id
    end

    def copy(id)
      must_exist(id)
      pg("pg_basebackup", "-h", socket("vol-old"), "-D", path("vol", id), "-R", "-X", "stream", "-c", "fast", "--no-sync")
    end

    def wipe(id)
      FileUtils.rm_rf(path("vol", id))
      FileUtils.mkdir_p(path("vol", id), mode: 0o700)
      @note.call("wipe the half-written copy on #{id}", nil)
    end

    def start(id)
      must_exist(id)
      pg("pg_ctl", "start", "-w", "-t", "20", "-D", path("vol", id), "-l", path("log", "#{id}.log"), "-o", "-k #{socket(id)}")
    end

    def stop(id)
      must_exist(id)
      pg("pg_ctl", "stop", "-w", "-t", "20", "-m", "fast", "-D", path("vol", id))
    end

    def promote(id)
      must_exist(id)
      pg("pg_ctl", "promote", "-w", "-t", "20", "-D", path("vol", id))
    end

    def point(id)
      File.symlink(socket(id), path("address.next"))
      File.rename(path("address.next"), address)
      @note.call("point the address at #{id}", nil)
    end

    def delete(id)
      must_exist(id)
      raise StepFailed, "delete refused: #{id} is in use by a running server" if postmaster(id)

      FileUtils.rm_rf([path("vol", id), path("vol", "#{id}.tag"), socket(id)])
      @note.call("delete volume #{id}", nil)
    end

    def up?
      connect(address) { |c| c.exec("SELECT pg_is_in_recovery()").getvalue(0, 0) == "f" }
    rescue PG::Error
      false
    end

    def connect(host)
      connection = PG.connect(host: host, dbname: DATABASE, connect_timeout: 3)
      yield connection
    ensure
      connection&.close
    end

    def volumes = Dir.children(path("vol")).reject { |f| f.end_with?(".tag") }.sort

    def postmaster(id)
      pid = File.foreach(path("vol", id, "postmaster.pid")).first.to_i
      Process.kill(0, pid) && pid
    rescue Errno::ENOENT, Errno::ESRCH, NoMethodError
      nil
    end

    # Kill whatever still runs and remove the folder.
    def destroy
      pids = Dir.exist?(path("vol")) ? volumes.filter_map { |v| postmaster(v) } : []
      pids.each { |pid| signal(:QUIT, pid) }
      deadline = Process.clock_gettime(Process::CLOCK_MONOTONIC) + 3
      until pids.none? { |pid| running?(pid) }
        pids.each { |pid| signal(:KILL, pid) } if Process.clock_gettime(Process::CLOCK_MONOTONIC) > deadline
        sleep 0.02
      end
      FileUtils.rm_rf(@root)
    end

    private

    def path(*parts) = File.join(@root, *parts)
    def must_exist(id) = volume?(id) || raise(StepFailed, "volume #{id} does not exist")

    def ask(id, sql)
      connect(socket(id)) { |c| c.exec(sql).getvalue(0, 0) }
    end

    def control(id, label)
      out, = Open3.capture2e("#{PG_BIN}/pg_controldata", "-D", path("vol", id))
      out[/^#{label}:\s+(\S+)/, 1]
    end

    def pg(command, *args)
      # The server keeps the worker's output pipe open unless its own output goes to the log file.
      out, status = Open3.capture2e("#{PG_BIN}/#{command}", *args, stdin_data: "")
      words = tidy([command, *args].join(" ")).sub(/ -w -t 20/, "")
      said = tidy(out).lines.map(&:strip).reject(&:empty?)
      refusal = said.grep(/error|could not|not in|does not|not empty/i).first || said.last || "#{command} failed"
      @note.call(words, status.success? ? said.last : refusal)
      raise StepFailed, refusal unless status.success?
    end

    def tidy(text)
      text.gsub(%r{#{Regexp.escape(@root)}/(vol|run|log)/}, "")
    end

    def signal(name, pid)
      Process.kill(name, pid)
    rescue Errno::ESRCH
      nil
    end

    # In a container the web server is process 1, so dead servers wait for it to collect them.
    def running?(pid)
      return false if File.read("/proc/#{pid}/stat")[/\) (\w)/, 1] == "Z"

      true
    rescue Errno::ENOENT, Errno::ESRCH
      false
    end
  end
end
