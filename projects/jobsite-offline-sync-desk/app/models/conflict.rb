class Conflict < ApplicationRecord
  belongs_to :change

  scope :unresolved, -> { where(resolution: nil).order(:id) }
end
