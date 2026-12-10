class Change < ApplicationRecord
  has_many :conflicts, dependent: :delete_all
end
