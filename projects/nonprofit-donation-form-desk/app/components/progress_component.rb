class ProgressComponent < ViewComponent::Base
  def initialize(raised_cents:, goal_cents:)
    @raised_cents, @goal_cents = raised_cents, goal_cents
  end

  def percent = [(@raised_cents * 100.0 / @goal_cents).round, 100].min
end
