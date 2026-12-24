module PavedRoad
  module Slo
    Status = Struct.new(:objective, :sli, :burn, :budget_left, :requests, :errors)

    def self.status(series, objective)
      requests = series.requests.sum
      errors = series.errors.sum
      ratio = errors.fdiv(requests)
      burn = ratio / budget_ratio(objective)
      Status.new(objective, (1 - ratio) * 100, burn, (1 - burn) * 100, requests, errors)
    end

    def self.budget_ratio(objective) = 1 - (objective / 100.0)
  end
end
