class Student < ApplicationRecord
  belongs_to :family
  has_many :enrollments
  has_many :attendance_records
  has_many :attendance_notes

  def age_on(date)
    date.year - birth_date.year - ((date.month > birth_date.month || (date.month == birth_date.month && date.day >= birth_date.day)) ? 0 : 1)
  end
end
