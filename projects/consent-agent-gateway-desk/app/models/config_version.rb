class ConfigVersion < ApplicationRecord
  def config = JSON.parse(body)

  def self.published(tenant) = where(tenant: tenant, status: "published").order(number: :desc).first
  def self.draft(tenant)
    latest = where(tenant: tenant).order(number: :desc).first
    latest if latest&.status == "draft"
  end

  def self.next_number(tenant) = where(tenant: tenant).maximum(:number).to_i + 1
end
