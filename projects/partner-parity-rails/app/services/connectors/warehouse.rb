module Connectors
  class Warehouse < Base
    title "Warehouse"

    inbound :stock, by: %i[push pull] do
      key "item_code"
      field :on_hand, from: "qty_on_shelf", as: :integer
    end

    inbound :fulfillment, by: %i[push pull] do
      key "order_ref"
      field :state, from: "status", as: { "ALLOCATED" => "paid", "PICKING" => "picking", "DISPATCHED" => "shipped" }
    end
  end
end
