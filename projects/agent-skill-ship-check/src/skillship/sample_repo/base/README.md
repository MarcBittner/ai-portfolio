# parcel

Prices for a small parcel service. Every price goes through the shared modules:
units, zones, rates, surcharges and tax. Quote functions live in parcel/quotes,
one file each. Inputs that cannot be true (a negative size, weight or amount)
raise ValueError. Everything here is made up.
