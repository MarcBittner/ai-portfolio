from dataclasses import dataclass


@dataclass(frozen=True)
class Item:
    sku: str
    trade: str
    name: str
    sizes: tuple[str, ...]
    words: tuple[str, ...]
    price_cents: int


def _item(sku: str, trade: str, name: str, sizes: str, words: str, price: float) -> Item:
    return Item(sku, trade, name, tuple(sizes.split()), tuple(words.split()), round(price * 100))


CATALOG: tuple[Item, ...] = (
    _item("EL-NM122-250", "electrical", "NM-B cable 12/2 with ground, 250 ft", "12/2 250ft",
          "romex nm cable wire", 118.40),
    _item("EL-NM142-250", "electrical", "NM-B cable 14/2 with ground, 250 ft", "14/2 250ft",
          "romex nm cable wire", 82.10),
    _item("EL-EMT050", "electrical", "EMT conduit 1/2 in x 10 ft", "1/2",
          "emt conduit", 7.85),
    _item("EL-EMT075", "electrical", "EMT conduit 3/4 in x 10 ft", "3/4",
          "emt conduit", 12.60),
    _item("EL-BRK20-1P", "electrical", "Breaker 20 A single pole", "20a 1p",
          "breaker circuit", 8.95),
    _item("EL-BRK20-GFCI", "electrical", "Breaker 20 A single pole GFCI", "20a 1p",
          "breaker circuit gfci", 54.00),
    _item("PL-COP050", "plumbing", "Copper pipe type L 1/2 in x 10 ft", "1/2",
          "copper pipe type-l", 24.30),
    _item("PL-COP075", "plumbing", "Copper pipe type L 3/4 in x 10 ft", "3/4",
          "copper pipe type-l", 39.75),
    _item("PL-PEXA050", "plumbing", "PEX-A tubing 1/2 in x 100 ft, red", "1/2 100ft",
          "pex tubing red", 46.00),
    _item("PL-PEXA050B", "plumbing", "PEX-A tubing 1/2 in x 100 ft, blue", "1/2 100ft",
          "pex tubing blue", 46.00),
    _item("PL-BV075", "plumbing", "Brass ball valve 3/4 in, full port", "3/4",
          "ball valve brass shutoff", 14.20),
    _item("PL-ELB050", "plumbing", "Copper 90 elbow 1/2 in", "1/2",
          "copper elbow 90 fitting", 0.92),
    _item("HV-COND2T", "hvac", "Condensing unit 2 ton, 14.3 SEER2", "2ton",
          "condenser condensing unit ac", 1210.00),
    _item("HV-COND3T", "hvac", "Condensing unit 3 ton, 14.3 SEER2", "3ton",
          "condenser condensing unit ac", 1495.00),
    _item("HV-LINE38", "hvac", "Line set 3/8 x 3/4, 25 ft", "3/8 3/4 25ft",
          "line set lineset refrigerant", 96.50),
    _item("HV-CAP455", "hvac", "Dual run capacitor 45/5 uF", "45/5",
          "capacitor run dual", 11.30),
    _item("HV-TSTAT", "hvac", "Programmable thermostat, 24 V", "24v",
          "thermostat programmable", 38.00),
    _item("RF-SHG-CHAR", "roofing", "Architectural shingle, charcoal, bundle", "",
          "shingle shingles architectural charcoal bundle", 36.80),
    _item("RF-SHG-WOOD", "roofing", "Architectural shingle, weathered wood, bundle", "",
          "shingle shingles architectural weathered wood bundle", 36.80),
    _item("RF-UNDER10", "roofing", "Synthetic underlayment, 10 square roll", "10sq",
          "underlayment synthetic felt roll", 74.00),
    _item("RF-DRIP10", "roofing", "Drip edge, white, 10 ft", "10ft",
          "drip edge white", 8.40),
    _item("RF-NAIL125", "roofing", "Coil roofing nails 1-1/4 in, box", "1-1/4",
          "nails coil roofing", 41.00),
)

BY_SKU = {i.sku: i for i in CATALOG}
