class Import < ApplicationRecord
  has_many :bookings, dependent: :destroy
  has_many :import_rejects, dependent: :destroy

  def mapping = JSON.parse(mapping_json)
  def mapping_sources = JSON.parse(mapping_sources_json)
  def imported? = state == "imported"
  def variance_cents = control_total_cents - accepted_total_cents
  def unexplained_cents = variance_cents - rejected_total_cents
  def balanced? = unexplained_cents.zero?
end
