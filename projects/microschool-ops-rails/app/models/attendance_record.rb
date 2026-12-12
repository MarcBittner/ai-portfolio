class AttendanceRecord < ApplicationRecord
  STATUSES = %w[present late absent].freeze
  belongs_to :student
  validates :status, inclusion: { in: STATUSES }
end
