module School
  module_function

  def actor = "Director Amara Lindqvist"

  def today
    day = Date.current
    day -= 1 while day.saturday? || day.sunday?
    day
  end

  def week_of(day) = day.beginning_of_week
end
