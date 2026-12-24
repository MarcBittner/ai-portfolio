require "yaml"

module PavedRoad
  # Prometheus alerting rules over the metric names that RackMetrics and SidekiqMiddleware export.
  module Rules
    def self.for(service, objective = service.target)
      budget = Slo.budget_ratio(objective).round(6)
      rules = [
        burn(service, "page", budget, Alerts::PAGE, "5m"),
        burn(service, "ticket", budget, Alerts::TICKET, "1h")
      ]
      rules << queue(service) if service.jobs?
      { "groups" => [{ "name" => "#{service.id}-slo", "rules" => rules }] }.to_yaml.delete_prefix("---\n")
    end

    def self.duration(buckets)
      minutes = buckets * 5
      minutes % 1440 == 0 ? "#{minutes / 1440}d" : minutes % 60 == 0 ? "#{minutes / 60}h" : "#{minutes}m"
    end

    def self.ratio(service, range)
      "sum(rate(http_requests_total{service=\"#{service.id}\",status=~\"5..\"}[#{range}])) / " \
        "sum(rate(http_requests_total{service=\"#{service.id}\"}[#{range}]))"
    end

    def self.burn(service, severity, budget, windows, hold)
      expr = windows.map do |w|
        limit = (w.factor * budget).round(6)
        "(#{ratio(service, duration(w.long))} > #{limit} and #{ratio(service, duration(w.short))} > #{limit})"
      end.join(" or ")
      alert(service, "ErrorBudgetBurn#{severity.capitalize}", expr, severity, hold == "1h" ? "1h" : "0m",
            "#{service.name} is spending its error budget too fast")
    end

    def self.queue(service)
      limit = service.tier_info.queue_latency_s
      alert(service, "QueueLatencyHigh",
            "max(sidekiq_queue_latency_seconds{queue=\"#{service.queue}\"}) > #{limit}", "page", "5m",
            "Jobs on #{service.queue} wait more than #{limit} s")
    end

    def self.alert(service, name, expr, severity, hold, summary)
      {
        "alert" => "#{service.id.split('-').map(&:capitalize).join}#{name}",
        "expr" => expr,
        "for" => hold,
        "labels" => { "severity" => severity, "team" => service.team },
        "annotations" => { "summary" => summary, "runbook" => "runbooks/#{service.id}.md" }
      }
    end
  end
end
