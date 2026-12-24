module Connectors
  class Marketplace < Base
    title "Marketplace"

    inbound :order, by: %i[push pull] do
      key "orderId"
      field :sku, from: "lineSku"
      field :quantity, from: "units", as: :integer
    end

    outbound :availability do
      key "sku"
      field :available, from: "sellableQty", as: :integer
    end
  end
end
