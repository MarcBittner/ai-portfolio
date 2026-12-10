class Event < ApplicationRecord
  def self.log(text) = create!(text: text.first(300))
end
