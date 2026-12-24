class Switch < ApplicationRecord
  def self.on?(name) = where(name: name, on: true).exists?

  def self.set(name, value)
    upsert({ name: name, on: value }, unique_by: :name)
  end
end
