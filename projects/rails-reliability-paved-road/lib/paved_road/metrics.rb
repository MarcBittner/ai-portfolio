module PavedRoad
  # The drop-in instrumentation: one registry, a Rack middleware and a Sidekiq server middleware.
  class Registry
    def initialize
      @lock = Mutex.new
      @counters = Hash.new(0)
      @gauges = {}
    end

    def increment(name, labels, by = 1) = @lock.synchronize { @counters[[name, labels]] += by }
    def gauge(name, labels, value) = @lock.synchronize { @gauges[[name, labels]] = value }

    def render
      @lock.synchronize do
        @counters.merge(@gauges).map do |(name, labels), value|
          "#{name}{#{labels.map { |k, v| "#{k}=\"#{v}\"" }.join(',')}} #{value}\n"
        end.sort.join
      end
    end
  end

  def self.registry = @registry ||= Registry.new

  class RackMetrics
    def initialize(app, registry, service: "paved-road-demo")
      @app = app
      @registry = registry
      @service = service
    end

    def call(env)
      started = clock
      status = 500
      response = @app.call(env)
      status = response[0]
      response
    ensure
      labels = { service: @service, status: status }
      @registry.increment("http_requests_total", labels)
      @registry.increment("http_request_duration_seconds_sum", labels, (clock - started).round(6))
    end

    private

    def clock = Process.clock_gettime(Process::CLOCK_MONOTONIC)
  end

  class SidekiqMiddleware
    def initialize(registry = PavedRoad.registry)
      @registry = registry
    end

    def call(_worker, job, queue)
      enqueued = job["enqueued_at"]
      if enqueued
        # Sidekiq 8 writes milliseconds, earlier versions seconds.
        enqueued /= 1000.0 if enqueued > 100_000_000_000
        @registry.gauge("sidekiq_queue_latency_seconds", { queue: queue }, [Time.now.to_f - enqueued, 0].max.round(3))
      end
      yield
      @registry.increment("sidekiq_jobs_total", { queue: queue, outcome: "ok" })
    rescue StandardError
      @registry.increment("sidekiq_jobs_total", { queue: queue, outcome: "error" })
      raise
    end
  end
end
