class Workspace < ActiveRecord::Base
  has_many :aircraft, -> { order(:id) }, class_name: "Aircraft"
  has_many :flights, -> { order(:departs_at, :id) }
  has_many :quotes, -> { order(id: :desc) }
  has_many :position_reports, -> { order(id: :desc) }
end
