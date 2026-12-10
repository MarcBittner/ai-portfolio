class Task < ApplicationRecord
  STATUSES = %w[open in_progress blocked done].freeze
  EDITABLE = %w[title status assignee priority note].freeze

  scope :board, -> { where.not(sheet: "LOAD").order(:uid) }

  def self.next_seq = maximum(:seq).to_i + 1
end
