# Hire, build, both or neither. Each answer carries the numbers that led to it.
class Verdict
  LONGEST_BRIDGE_WEEKS = 12

  def initialize(ask, settings, gap:, hours:, tuning:, aside:, spent:, everything:, kept:)
    @ask, @settings, @gap, @hours = ask, settings, gap, hours
    @tuning, @aside, @spent, @everything, @kept = tuning, aside, spent, everything, kept
  end

  def to_h
    kind, headline, reasons = decide
    { kind:, headline:, reasons:, mode:, saved:, gap_after:, months:, tool_cost: @settings.tool_cost,
      hire_cost: @settings.hire_cost, hire_adds: @settings.case_hours * @ask.people_asked,
      fresh_cases:, fresh_weeks: }
  end

  private

  def decide
    return ["no_gap", "Nothing to decide: the team has the hours", [no_gap_reason]] if @gap <= 0
    return cannot_close if @gap > possible
    return still_wrong if known_rate > @settings.tolerance / 100.0
    return not_yet if @aside.nil? && !single_week?
    if @settings.tool_cost > @settings.hire_cost
      return ["hire", "Open the role. The tool costs more than the person",
              ["The first year of the tool costs #{dollars(@settings.tool_cost)}, the person #{dollars(@settings.hire_cost)}."]]
    end
    return build if gap_after <= 0

    bridge
  end

  def cannot_close
    reasons = ["The team is #{h(@gap)} short a week. With this rule the #{@ask.tool_name} gives back #{h(possible)} at best, " \
               "counting only the cases it gets right and no time to check them."]
    if worth_building?
      reasons << "Those hours are worth #{dollars(hours_value)} a year at the price of the hire. The tool costs #{dollars(@settings.tool_cost)} in its first year, so build it as well."
      ["hire_and_build", "Open the role. The tool helps but cannot replace it", reasons]
    else
      reasons << "Those hours are worth #{dollars(hours_value)} a year and the tool costs #{dollars(@settings.tool_cost)} in its first year, so leave it."
      ["hire", "Open the role. The tool is not worth building", reasons]
    end
  end

  # Approval is a check on a rule that is nearly right. People stop looking when they reject one case in ten.
  def still_wrong
    ["not_yet", "Do not ship this rule: it still gets cases wrong",
     ["In #{@everything[:different]} of the #{@everything[:acted]} cases it acted on, the tool did something else than the person did. That is #{number(known_rate * 100)}%, and you accept #{number(@settings.tolerance)}%.",
      "Turn on the stops that catch them. The tool then leaves those cases to a person."]]
  end

  def not_yet
    first = if @tuning[:different].zero?
              "It agrees with the person in all #{@tuning[:acted]} cases it acted on. But the stops were chosen on those same cases."
            else
              "It differs from the person in #{@tuning[:different]} of #{@tuning[:acted]} cases, and the stops were chosen on those same cases."
            end
    ["not_yet", "Nearly: the rule was only tried on the cases it was written from", [first, "Open the weeks kept aside. They are the real test."]]
  end

  def build
    how = mode == "alone" ? "Let the tool act alone" : "Ship the tool with a person approving each case"
    reasons = [mode_reason, "That gives back #{h(saved)} a week against #{h(@gap)} missing."]
    reasons << (months ? "At #{number(@settings.growth)}% more cases a month the gap is back in about #{number(months)} months. Look at the role again before then." : "Cases are not growing, so the gap stays closed.")
    ["build", "Do not open the role now. #{how}", reasons]
  end

  def bridge
    if alone_closes? && fresh_weeks && fresh_weeks <= LONGEST_BRIDGE_WEEKS
      return ["bridge", "Hold the role. Cover #{h(gap_after)} a week until the tool may act alone",
              [mode_reason, "With approvals the team is still #{h(gap_after)} short. Without them the gap closes."]]
    end
    if alone_closes? && fresh_weeks
      return ["bridge", "Slow road: #{fresh_weeks} weeks of approvals before the tool closes the gap",
              [mode_reason, "Until then the team is #{h(gap_after)} short a week. If that hurts, open the role."]]
    end
    ["hire_and_build", "Open the role. The tool leaves #{h(gap_after)} a week uncovered",
     [mode_reason, "It gives back #{h(saved)} a week against #{h(@gap)} missing."]]
  end

  def mode
    return nil if @aside.nil? && !single_week?

    !single_week? && !@spent && @aside[:worst_rate] <= @settings.tolerance / 100.0 ? "alone" : "approved"
  end

  def mode_reason
    allowed = "#{number(@settings.tolerance)}%"
    return "There is only one week in this log, so nothing could be kept aside. A person approves each case." if single_week?
    if @spent
      return "You changed the rule after opening the kept weeks, so they no longer count as a test. A person approves the next #{fresh_cases} cases. If all are right, the tool may act alone."
    end

    seen = "On the kept weeks it differed in #{@aside[:different]} of #{@aside[:acted]} cases. The true rate could be as high as #{number(@aside[:worst_rate] * 100)}%"
    if mode == "alone"
      "#{seen}, within the #{allowed} you accept."
    else
      "#{seen}, above the #{allowed} you accept. So a person approves each case until #{fresh_cases} in a row are right."
    end
  end

  def no_gap_reason
    "#{h(@hours)} of cases a week against #{h(@settings.capacity)} of people. Neither a hire nor a tool is needed for this load."
  end

  def single_week? = @kept.zero?
  def known_rate = @everything[:acted].zero? ? 0 : @everything[:different].to_f / @everything[:acted]
  def possible = @everything[:possible_hours]
  def alone_closes? = @everything[:alone_hours] >= @gap
  def saved = mode == "alone" ? @everything[:alone_hours] : @everything[:approved_hours]
  def gap_after = @gap - saved
  def hours_value = (possible / (@settings.case_hours * @ask.people_asked) * @settings.hire_cost).round
  def worth_building? = hours_value > @settings.tool_cost

  def months
    left = @hours - saved
    return nil if @settings.growth.zero? || left <= 0 || left > @settings.capacity

    Math.log(@settings.capacity / left) / Math.log(1 + @settings.growth / 100.0)
  end

  def fresh_cases = mode == "approved" ? Certainty.clean_run_needed(@settings.tolerance / 100.0) : nil

  def fresh_weeks
    return nil if fresh_cases.nil? || @everything[:acted_a_week].zero?

    (fresh_cases / @everything[:acted_a_week]).ceil
  end

  def h(hours) = "#{number(hours)} h"
  def number(value) = format("%.1f", value).delete_suffix(".0")
  def dollars(value) = CaseTool.dollars(value)
end
