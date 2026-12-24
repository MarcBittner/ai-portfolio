# One query for the whole stock page, built with Arel: products joined to stock, with open orders counted.
class StockReport
  def self.rows
    products = Product.arel_table
    stock = StockItem.arel_table
    orders = Order.arel_table
    open_orders = orders[:state].in(%w[paid picking])
    units = Arel::Nodes::NamedFunction.new("COALESCE", [orders[:quantity].sum.filter(open_orders), Arel.sql("0")])

    query = products
      .join(stock).on(stock[:sku].eq(products[:sku]))
      .join(orders, Arel::Nodes::OuterJoin).on(orders[:sku].eq(products[:sku]))
      .group(products[:id], stock[:id])
      .order(products[:sku])
      .project(products[:sku], products[:title], products[:price_cents], products[:currency], stock[:on_hand], stock[:reserved],
        (stock[:on_hand] - stock[:reserved]).as("available"), units.as("units_to_ship"))

    Product.connection.select_all(query.to_sql, "stock report").to_a
  end
end
