module ConnectionBudget
  DEFAULTS = { web_pods: 12, puma_workers: 4, puma_threads: 5, worker_pods: 6, sidekiq_concurrency: 15,
               surge_percent: 25, cron_jobs: 8, max_connections: 400, reserved: 20 }.freeze

  def self.calculate(input = {})
    v = DEFAULTS.to_h { |k, d| [k, (Integer(input[k].to_s, exception: false) || d).clamp(0, 10_000)] }
    web = v[:web_pods] * v[:puma_workers] * v[:puma_threads]
    workers = v[:worker_pods] * v[:sidekiq_concurrency]
    surge = (v[:web_pods] * v[:surge_percent] / 100.0).ceil * v[:puma_workers] * v[:puma_threads] +
            (v[:worker_pods] * v[:surge_percent] / 100.0).ceil * v[:sidekiq_concurrency]
    steady = web + workers + v[:cron_jobs]
    limit = v[:max_connections] - v[:reserved]
    { input: v, web:, workers:, surge:, steady:, peak: steady + surge, limit:, fits_steady: steady <= limit, fits_rollout: steady + surge <= limit }
  end
end
