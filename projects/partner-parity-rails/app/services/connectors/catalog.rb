module Connectors
  class Catalog < Base
    title "Product system"

    inbound :product, by: %i[pull] do
      key "style_code"
      field :title, from: "name"
      field :price_cents, from: "retail_price", as: :cents
      field :currency, from: "ccy", as: :upcase
    end
  end
end
