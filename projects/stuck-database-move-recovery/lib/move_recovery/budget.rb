module MoveRecovery
  # What one outage costs of a month's uptime promise.
  module Budget
    MONTH_MINUTES = 30 * 24 * 60

    module_function

    def allowed_minutes(promise) = MONTH_MINUTES * (100 - promise) / 100.0

    def spend(answer_minutes:, repair_seconds:, promise:)
      minutes = answer_minutes + (repair_seconds / 60.0)
      { "outage_minutes" => minutes, "allowed_minutes" => allowed_minutes(promise),
        "percent_of_month" => (100 * minutes / allowed_minutes(promise)).round }
    end
  end
end
