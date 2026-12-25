# The page a hiring committee keeps: what was asked, what the replay showed, what stops the tool.
class Note
  def initialize(ask, settings, workload, tuning, aside, spent, verdict)
    @ask, @settings, @workload, @tuning, @aside, @spent, @verdict = ask, settings, workload, tuning, aside, spent, verdict
  end

  def to_s
    [
      "# #{@ask.team}: #{@ask.people_asked} more #{@ask.role}?", "",
      "**#{@verdict[:headline]}.**", "", *@verdict[:reasons].map { "- #{_1}" }, "",
      "## The load", "",
      "- #{n(@workload[:hours])} h of cases a week, #{n(@settings.capacity)} h of people",
      *@workload[:rows].map { "- #{_1['kind']}: #{n(_1['hours_a_week'])} h a week" }, "",
      "## The replay", "",
      "- Rule: #{@ask.tool::RULE}", "- Highest amount: #{CaseTool.dollars(@settings.limit)}",
      "- Hands over when: #{stops}", "- Weeks used to write the rule: #{score(@tuning)}",
      "- Weeks kept aside: #{@aside ? score(@aside) : 'not opened'}#{' (opened before the last change of the rule)' if @spent}",
      "- First year: tool #{CaseTool.dollars(@verdict[:tool_cost])}, person #{CaseTool.dollars(@verdict[:hire_cost])}",
      *after_launch, ""
    ].join("\n")
  end

  private

  def after_launch
    return [] unless @verdict[:mode]

    ["", "## After launch", "",
     "- Measure: hours a week on #{@ask.tool::KIND.downcase}s in the case log, now #{n(lane_hours)} h",
     "- Expected: #{n(lane_hours - @verdict[:saved])} h",
     "- Switch it off if four weeks pass and less than half of the #{n(@verdict[:saved])} h has come back",
     "- Owner: write one name here before launch"]
  end

  def lane_hours = @workload[:rows].find { _1["kind"] == @ask.tool::KIND }.to_h.fetch("hours_a_week", 0)

  def stops
    on = @settings.stops.map { @ask.tool.stop(_1).label.downcase }
    on.empty? ? "never, except above the highest amount" : on.join("; ")
  end

  def score(part) = "acted on #{part[:acted]} of #{part[:cases]}, differed from the person in #{part[:different]}"
  def n(value) = format("%.1f", value).delete_suffix(".0")
end
