# Order.InvalidAddress: order has no shipping address
ValidateOrder rejects an order without a shipping address. Retrying cannot help because the data does not change, so the fulfillment message ends in the dead-letter queue.
What to do: correct the shipping address on the order, then redrive. No payment was taken and no stock was reserved.
