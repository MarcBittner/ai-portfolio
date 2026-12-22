# Shipping.Rejected: carrier refused the shipment
CreateShipment does not retry a rejection. The workflow refunds the payment, releases the stock and ends as Cancelled.
What to do: check the parcel dimensions for the item and ask the customer to order again.
