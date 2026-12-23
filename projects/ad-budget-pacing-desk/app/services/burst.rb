# Many ad requests at once against a scratch budget, so live campaigns are untouched.
module Burst
  THREADS = 20
  Result = Data.define(:mode, :requests, :room, :served, :price_micros) do
    def over_micros = [served - room, 0].max * price_micros
  end

  module_function

  def run(mode:, requests: 200, room: 50, price_micros: 20_000)
    key = "burst:#{SecureRandom.hex(8)}"
    budget = room * price_micros
    served = Queue.new
    jobs = Queue.new
    requests.times { jobs << true }
    jobs.close
    Array.new(THREADS) do
      Thread.new do
        while jobs.pop
          served << true if mode == "atomic" ? atomic(key, price_micros, budget) : read_then_write(key, price_micros, budget)
        end
      end
    end.each(&:join)
    Result.new(mode, requests, room, served.size, price_micros)
  ensure
    REDIS.del(key) if key
  end

  def atomic(key, price, budget)
    REDIS.eval(Counters::RESERVE, keys: [key, "#{key}:seen"], argv: [price, budget, 1_000_000, budget]) == "ok"
  end

  def read_then_write(key, price, budget)
    return false if REDIS.get(key).to_i + price > budget

    sleep 0.002 # stands in for the rest of the request between the check and the write
    REDIS.incrby(key, price)
    true
  end
end
