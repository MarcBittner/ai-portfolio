class WaitlistEntry < ApplicationRecord
  belongs_to :enrollment
  belongs_to :cohort

  scope :waiting, -> { where(status: "waiting") }
  scope :promoted, -> { where(status: "promoted") }

  def waiting? = status == "waiting"
  def sent? = notice_sent_at.present?
  def student = enrollment.student
  def family = student.family

  def position
    return nil unless waiting?

    cohort.waitlist_entries.waiting.where("id <= ?", id).count
  end

  def blockers
    enrollment.open_flags.map { |f| f[:rule] }
  end
end
