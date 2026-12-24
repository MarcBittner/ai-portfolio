module PavedRoad
  # Risks that no page has announced yet, ranked by how soon they bite.
  module Opportunities
    Finding = Struct.new(:service, :kind, :title, :evidence, :action, :days, :trend, keyword_init: true)

    SATURATION = 0.85
    THREAD_EUR_MONTH = 18
    HORIZON_DAYS = 120

    def self.all(services = Catalog::SERVICES)
      found = services.flat_map { |s| [latency(s), queue(s), slow_burn(s), idle(s)].compact }
      found.sort_by { |f| [f.days || Float::INFINITY, f.service.id] }
    end

    def self.weekly_growth(values)
      (values.last.fdiv(values.first))**(1.0 / (values.size - 1)) - 1
    end

    def self.days_to(current, limit, growth)
      return 0 if current >= limit
      return nil if growth <= 0.005

      (Math.log(limit.fdiv(current)) / Math.log(1 + growth) * 7).ceil
    end

    def self.latency(service)
      weeks = Telemetry.weekly_p95(service)
      growth = weekly_growth(weeks)
      limit = service.tier_info.latency_ms
      days = days_to(weeks.last, limit, growth)
      return unless growth > 0.03 && days && days <= HORIZON_DAYS

      Finding.new(service: service, kind: "Latency creep", days: days, trend: weeks,
                  title: "p95 latency is rising #{(growth * 100).round(1)}% a week",
                  evidence: "p95 went from #{weeks.first} ms to #{weeks.last} ms in six weeks. The limit for the #{service.tier} tier is #{limit} ms.",
                  action: "Trace the slowest endpoint, check query plans on the tables that grew, set a latency SLO now while it still passes.")
    end

    def self.utilisation(service, jobs_per_min)
      (jobs_per_min / 60.0) * service.job_seconds / service.threads
    end

    def self.queue(service)
      return unless service.jobs?

      weeks = Telemetry.weekly_jobs(service)
      growth = weekly_growth(weeks)
      now = utilisation(service, weeks.last)
      days = days_to(now, SATURATION, growth)
      return unless days && days <= HORIZON_DAYS

      needed = ((weeks.last * ((1 + growth)**8)) / 60.0 * service.job_seconds / 0.7).ceil
      Finding.new(service: service, kind: "Queue saturation", days: days, trend: weeks,
                  title: "Sidekiq queue #{service.queue} runs out of threads",
                  evidence: "#{(now * 100).round}% of #{service.threads} threads are busy at #{weeks.last} jobs a minute, growing #{(growth * 100).round(1)}% a week. Above #{(SATURATION * 100).round}% queue latency climbs fast.",
                  action: "Raise to #{needed} threads (room for eight weeks of growth), or cut job time. Alert on queue latency over #{service.tier_info.queue_latency_s} s.")
    end

    def self.slow_burn(service)
      series = Telemetry.for(service)
      status = Slo.status(series, service.target)
      return unless status.burn > 1.0 && Alerts.burn_rate(series, service.target, Alerts::PAGE).episodes.empty?

      Finding.new(service: service, kind: "Slow budget leak", days: 0, trend: nil,
                  title: "Error budget leaks without ever paging",
                  evidence: "Burn rate #{status.burn.round(2)}: a 30-day budget lasts about #{(Telemetry::DAYS / status.burn).floor} days, and no paging rule fires.",
                  action: "Open a ticket from the slow-burn rule, group errors by cause and fix the largest one.")
    end

    def self.idle(service)
      return unless service.jobs?

      now = utilisation(service, service.jobs_per_min)
      return unless now < 0.25

      keep = [(service.jobs_per_min / 60.0 * service.job_seconds / 0.5).ceil, 2].max
      saved = (service.threads - keep) * THREAD_EUR_MONTH
      Finding.new(service: service, kind: "Unused capacity", days: nil, trend: nil,
                  title: "Sidekiq queue #{service.queue} is over-provisioned",
                  evidence: "Only #{(now * 100).round}% of #{service.threads} threads are busy.",
                  action: "Run #{keep} threads (50% busy) and save about EUR #{saved} a month at an assumed EUR #{THREAD_EUR_MONTH} per thread.")
    end
  end
end
