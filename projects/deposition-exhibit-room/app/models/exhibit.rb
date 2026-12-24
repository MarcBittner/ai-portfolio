class Exhibit < ApplicationRecord
  belongs_to :room

  scope :marked, -> { where.not(number: nil).order(:number) }
  scope :tray_order, -> { order(Arel.sql("number NULLS LAST, id")) }

  def marked? = number.present?
  def label = marked? ? "Exhibit #{number}" : "Not yet marked"
end
