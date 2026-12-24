class StockItem < ApplicationRecord
  def available = on_hand - reserved
end
