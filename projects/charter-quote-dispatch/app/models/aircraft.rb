class Aircraft < ActiveRecord::Base
  self.table_name = "aircraft"
  belongs_to :workspace
  has_many :flights, -> { order(:departs_at) }

  def spec = Catalog::CATEGORIES.fetch(category)
end
