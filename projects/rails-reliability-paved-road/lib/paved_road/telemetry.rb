module PavedRoad
  # Invented, seeded request series: 30 days of 5-minute buckets.
  class Telemetry
    BUCKETS_PER_DAY = 288
    DAYS = 30
    SIZE = BUCKETS_PER_DAY * DAYS
    BLIPS = 14

    Series = Struct.new(:requests, :errors, :incident_ranges)

    CACHE = {}
    LOCK = Mutex.new

    def self.for(service)
      LOCK.synchronize { CACHE[service.id] ||= generate(service) }
    end

    def self.generate(service)
      rng = Random.new(service.id.sum * 7919)
      requests = Array.new(SIZE) do |i|
        hour = (i % BUCKETS_PER_DAY) / 12.0
        day_shape = 0.35 + 0.65 * Math.exp(-((hour - 13)**2) / 24.0)
        (service.rpm * 5 * day_shape * (0.9 + rng.rand * 0.2)).round
      end
      errors = requests.map { |r| (r * service.error_ratio * (0.4 + rng.rand * 1.2)).round }
      # Single-bucket spikes: a deploy restart or a partner timeout that heals by itself.
      BLIPS.times do
        i = rng.rand(SIZE)
        errors[i] = (requests[i] * (0.015 + rng.rand * 0.02)).round
      end
      ranges = service.incidents.map do |days_ago, minutes, ratio|
        start = SIZE - (days_ago * BUCKETS_PER_DAY) + 130
        range = start...(start + (minutes / 5.0).ceil)
        range.each { |i| errors[i] = (requests[i] * ratio).round }
        range
      end
      Series.new(requests.freeze, errors.freeze, ranges.freeze)
    end

    def self.weekly_p95(service, weeks = 6)
      rng = Random.new(service.id.sum * 31)
      Array.new(weeks) do |w|
        (service.p95_ms * ((1 + service.p95_growth)**(w - weeks + 1)) * (0.99 + rng.rand * 0.02)).round
      end
    end

    def self.weekly_jobs(service, weeks = 6)
      return [] unless service.jobs?

      Array.new(weeks) { |w| (service.jobs_per_min * ((1 + service.job_growth)**(w - weeks + 1))).round }
    end
  end
end
