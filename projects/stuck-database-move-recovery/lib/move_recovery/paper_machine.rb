module MoveRecovery
  # The machine in memory: volumes, servers and one address, with the same refusals as the real one.
  # It makes the predictions; the tests run the real one and compare.
  class PaperMachine
    Volume = Struct.new(:data, :server, :received, :rows, keyword_init: true)

    attr_reader :endpoint, :lost

    def self.from(ev)
      old, new = ev.values_at("old", "new")
      volumes = {}
      if old["volume"] == "present"
        volumes["vol-old"] = Volume.new(data: "complete", server: old["server"] == "running" ? "primary" : "none", rows: 0)
      end
      if new["volume"] == "present"
        # Unknown rows count as writes only where writes could have gone: on a complete copy that is no standby.
        unknown = new["data"] == "complete" && new["server"] != "standby" ? 1 : 0
        volumes["vol-new-1"] = Volume.new(data: new["data"], server: new["server"], rows: new["customer_rows"] || unknown,
                                          received: new["log_received"] && Lsn.to_i(new["log_received"]))
      end
      endpoint = ev["endpoint"] == "old" ? "vol-old" : "vol-new-1"
      new(volumes, endpoint, old["log_end"] && Lsn.to_i(old["log_end"]))
    end

    def initialize(volumes = nil, endpoint = "vol-old", log_end = 0x3000060)
      @volumes = volumes || { "vol-old" => Volume.new(data: "complete", server: "primary", rows: 0) }
      @endpoint, @log_end, @lost, @made = endpoint, log_end, false, @volumes.size - 1
      customer_writes
    end

    def new_volumes = @volumes.keys - ["vol-old"]
    def volume?(id) = @volumes.key?(id)
    def data(id) = @volumes.fetch(id).data
    def server(id) = @volumes.fetch(id).server
    def customer_rows(id) = @volumes.fetch(id).rows
    def log_end = @log_end && Lsn.to_s(@log_end)
    def log_received(id) = (r = @volumes.fetch(id).received) && Lsn.to_s(r)

    def create_volume
      id = "vol-new-#{[@made, 0].max + 1}"
      @made = [@made, 0].max + 1
      @volumes[id] = Volume.new(data: "none", server: "none", rows: 0)
      id
    end

    def copy(id)
      refuse "directory \"#{id}\" exists but is not empty" unless find(id).data == "none"
      refuse "could not connect to the old server" unless old_up?
      find(id).data = "complete"
    end

    def wipe(id) = find(id).data = "none"

    def start(id)
      volume = find(id)
      refuse "#{id} is already running" unless volume.server == "none"
      refuse "#{id} has no complete copy" unless volume.data == "complete"
      return volume.server = "primary" if id == "vol-old" || volume.rows.positive?

      volume.server = "standby"
      volume.received = @log_end + 8 if old_up? && @log_end
      customer_writes
    end

    def stop(id)
      refuse "#{id} is not running" if find(id).server == "none"
      # A clean stop ships its last record to a connected standby before it exits.
      if id == "vol-old" && @log_end
        @log_end += 0x38
        @volumes.each_value { |v| v.received = @log_end + 0x78 if v.server == "standby" }
      end
      find(id).server = "none"
    end

    def promote(id)
      refuse "server is not in standby mode" unless find(id).server == "standby"
      find(id).server = "primary"
      customer_writes
    end

    def point(id)
      @endpoint = id
      customer_writes
    end

    def delete(id)
      volume = find(id)
      refuse "#{id} is in use" unless volume.server == "none"
      @lost = true if volume.rows.positive? || (id == "vol-old" && behind?)
      @volumes.delete(id)
    end

    def up? = volume?(@endpoint) && server(@endpoint) == "primary"

    private

    def old_up? = volume?("vol-old") && server("vol-old") == "primary"

    def behind?
      serving = @volumes.reject { |id, _| id == "vol-old" }.values.last
      serving.nil? || serving.received.nil? || @log_end.nil? || serving.received <= @log_end
    end

    # The customer never stops writing, so a new server that has the address holds rows at once.
    def customer_writes
      return if @endpoint == "vol-old" || !up?

      @volumes[@endpoint].rows = [@volumes[@endpoint].rows, 1].max
    end

    def find(id) = @volumes[id] || refuse("#{id} does not exist")
    def refuse(why) = raise(StepFailed, why)
  end

  class PaperJournal
    attr_accessor :pending_volume
    attr_reader :volume, :closed

    def initialize(states = {}, volume: nil)
      @states, @volume = states.dup, volume
    end

    def state(step) = @states.fetch(step, "not started")
    def start(step) = @states[step] = "started"

    def done(step)
      @volume = @pending_volume || @volume
      @states[step] = "done"
    end

    def close(how) = @closed = how
  end
end
