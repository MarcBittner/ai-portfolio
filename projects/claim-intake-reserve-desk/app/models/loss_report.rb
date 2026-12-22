class LossReport < ApplicationRecord
  belongs_to :claim, optional: true
end
