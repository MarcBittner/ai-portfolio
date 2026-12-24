class JournalEntry < ApplicationRecord
  def self.note(source, message) = create!(source: source, message: message)
end
