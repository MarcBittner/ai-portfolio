# Replays a tool over cases people already closed. The newest quarter of the weeks is kept
# aside: a rule written while looking at a case proves nothing about the next one.
class Evaluation
  Outcome = Data.define(:item, :decision) do
    def acted? = decision.acted?
    def same? = acted? && decision.action == item.outcome
    def different? = acted? && !same?
  end

  def initialize(ask, settings, opened: nil)
    @ask = ask
    @settings = settings
    @opened = opened == true ? settings.signature : opened.presence
    @tool = ask.tool.new(stops_on: settings.stops, limit: settings.limit)
  end

  def to_h
    load_cases
    tuning = part(@tuning_weeks)
    opened = @opened.present? && @aside_weeks.any?
    spent = opened && @opened != @settings.signature
    aside = part(@aside_weeks, clean: !spent) if opened
    verdict = Verdict.new(@ask, @settings, gap: @workload[:hours] - @settings.capacity, hours: @workload[:hours],
                                           tuning:, aside:, spent:, kept: @aside_weeks.size,
                                           everything: @opened ? part(@weeks) : tuning).to_h
    {
      ask: @ask.id, settings: @settings.to_h, signature: @settings.signature, opened: @opened, spent:,
      workload: @workload.merge(capacity: @settings.capacity, gap: @workload[:hours] - @settings.capacity,
                                cases: WorkItem.where(team: @ask.id).count, sql: Workload::SQL),
      weeks: { tuning: @tuning_weeks, aside: @aside_weeks },
      stops: stop_effects, tuning:, aside:, verdict:,
      note: Note.new(@ask, @settings, @workload, tuning, aside, spent, verdict).to_s
    }
  end

  private

  def load_cases
    @workload = Workload.for(@ask.id)
    @weeks = WorkItem.where(team: @ask.id).distinct.order(:week).pluck(:week)
    kept = @weeks.size < 2 ? 0 : [@weeks.size / 4, 1].max
    @tuning_weeks = @weeks.first(@weeks.size - kept)
    @aside_weeks = @weeks.last(kept)
    items = WorkItem.where(team: @ask.id, kind: @ask.tool::KIND).order(:week, :id).to_a
    @outcomes = items.map { Outcome.new(_1, @tool.decide(_1.message, _1.facts)) }.group_by { _1.item.week }
  end

  def cases_in(weeks) = weeks.flat_map { @outcomes.fetch(_1, []) }

  # clean: the rule was fixed before these weeks were seen. Only then does the limit on the true rate hold.
  def part(weeks, clean: false)
    cases = cases_in(weeks)
    acted = cases.select(&:acted?)
    same, different = acted.partition(&:same?)
    minutes = same.sum { _1.item.minutes }
    per_week = 60.0 * weeks.size
    {
      weeks: weeks.size, cases: cases.size, acted: acted.size, same: same.size, different: different.size,
      handed_over: cases.size - acted.size, worst_rate: (Certainty.worst_rate(different.size, acted.size) if clean),
      possible_hours: minutes / per_week,
      alone_hours: (minutes - different.size * @settings.fix_minutes) / per_week,
      approved_hours: (minutes - acted.size * @settings.approve_minutes) / per_week,
      acted_a_week: acted.size.to_f / weeks.size, examples: examples(different)
    }
  end

  # One of each kind of difference before a second of any.
  def examples(different)
    groups = different.group_by { stop_for(_1.item)&.key }.values
    longest = groups.map(&:size).max || 0
    (0...longest).flat_map { |i| groups.filter_map { _1[i] } }.first(8).map do |o|
      stop = stop_for(o.item)
      { id: o.item.id, week: o.item.week, message: o.item.message, facts: o.item.facts, minutes: o.item.minutes,
        tool: o.decision.action, reason: o.decision.reason, person: o.item.outcome,
        caught_by: stop&.key, caught_label: stop&.label }
    end
  end

  def stop_for(item)
    more = @ask.tool.reads_more?(item.message)
    @ask.tool::STOPS.find { !@settings.stops.include?(_1.key) && _1.test.call(item.facts, more) }
  end

  # What each stop would catch and cost on its own, next to the bare rule. Kept weeks stay out until opened.
  def stop_effects
    bare = @ask.tool.new(stops_on: [], limit: @settings.limit)
    seen = cases_in(@opened ? @weeks : @tuning_weeks).filter_map do |o|
      decision = bare.decide(o.item.message, o.item.facts)
      [o.item, @ask.tool.reads_more?(o.item.message), decision.action != o.item.outcome] if decision.acted?
    end
    @ask.tool::STOPS.map do |stop|
      touched = seen.select { |item, more, _| stop.test.call(item.facts, more) }
      { key: stop.key, label: stop.label, why: stop.why, on: @settings.stops.include?(stop.key),
        touches: touched.size, catches: touched.count(&:last) }
    end
  end
end
