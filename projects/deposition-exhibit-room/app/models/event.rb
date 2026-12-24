class Event < ApplicationRecord
  belongs_to :room
  belongs_to :exhibit

  def sentence
    case action
    when "marked" then "marked as Exhibit #{exhibit.number}"
    when "shown" then "Exhibit #{exhibit.number}, page #{page} shown to all"
    when "withdrawn" then "Exhibit #{exhibit.number} taken off the screen"
    end
  end
end
