module PavedRoad
  # Multiwindow, multi-burn-rate alerts: Google SRE Workbook, "Alerting on SLOs".
  module Alerts
    Window = Struct.new(:long, :short, :factor)
    PAGE = [Window.new(12, 1, 14.4), Window.new(72, 6, 6.0)].freeze
    TICKET = [Window.new(864, 72, 1.0)].freeze
    MERGE_GAP = 6

    Result = Struct.new(:episodes, :caught, :incidents, :false_alarms)

    def self.burn_rate(series, objective, windows)
      errors = prefix(series.errors)
      requests = prefix(series.requests)
      budget = Slo.budget_ratio(objective)
      ratio = lambda do |i, width|
        from = [i + 1 - width, 0].max
        (errors[i + 1] - errors[from]).fdiv(requests[i + 1] - requests[from])
      end
      fired = (0...series.requests.size).map do |i|
        windows.any? do |w|
          ratio.call(i, w.long) > w.factor * budget && ratio.call(i, w.short) > w.factor * budget
        end
      end
      score(fired, series.incident_ranges)
    end

    # The rule many teams start with: page when one 5-minute bucket is above a fixed error share.
    def self.static_threshold(series, percent)
      fired = series.errors.zip(series.requests).map { |e, r| e * 100.0 > percent * r }
      score(fired, series.incident_ranges)
    end

    def self.score(fired, incidents)
      episodes = []
      fired.each_with_index do |on, i|
        next unless on

        if episodes.any? && i - episodes.last.end <= MERGE_GAP
          episodes[-1] = (episodes.last.begin..i)
        else
          episodes << (i..i)
        end
      end
      # An alert belongs to an incident when it starts inside it or shortly after it ends.
      hits = ->(episode, range) { episode.begin >= range.begin && episode.begin <= range.end + MERGE_GAP }
      caught = incidents.count { |r| episodes.any? { |e| hits.call(e, r) } }
      false_alarms = episodes.count { |e| incidents.none? { |r| hits.call(e, r) } }
      Result.new(episodes, caught, incidents.size, false_alarms)
    end

    def self.prefix(values)
      values.each_with_object([0]) { |v, acc| acc << acc.last + v }
    end
  end
end
