class Cohort < ApplicationRecord
  has_many :enrollments

  def seats_taken(except: nil)
    scope = enrollments.where(status: "approved")
    scope = scope.where.not(id: except.id) if except&.persisted?
    scope.count
  end
end
