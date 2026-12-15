class Cohort < ApplicationRecord
  has_many :enrollments
  has_many :waitlist_entries

  def seats_taken(except: nil)
    scope = enrollments.where(status: "approved")
    scope = scope.where.not(id: except.id) if except&.persisted?
    scope.count
  end

  def seats_free = seats - seats_taken
  def roster = enrollments.where(status: "approved").includes(student: :family).order(:id)
end
