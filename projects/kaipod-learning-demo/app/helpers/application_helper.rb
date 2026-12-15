module ApplicationHelper
  def money(cents)
    format("%s$%s", cents.negative? ? "-" : "", number_with_delimiter(format("%.2f", cents.abs / 100.0)))
  end

  def status_class(status) = "pill #{status.to_s.tr(' ', '-')}"
end
