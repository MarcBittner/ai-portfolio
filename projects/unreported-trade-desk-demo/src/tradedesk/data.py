"""Invented source files for one tax year, kept as the messy CSV text each source would hand over."""

YEAR = 2025

REGISTRY = """taxpayer_id,business_name,owner,address,phone,reported_sales
T-1001,Harbor Candle Company LLC,Dana Whitcomb,14 Quill St,(555) 201-4410,48000
T-1002,Northside Auto Detail Inc.,Luis Ferrer,880 Mallow Ave,555-201-7782,212000
T-1003,Bluefin Poke LLC,Mei Tanaka,3 Cannery Row,555.201.9034,390000
T-1004,Orchard Lane Bakery,Priya Raman,52 Orchard Lane,555-202-1188,265000
T-1005,Copperline Vintage,Sam Oduya,71 Foundry Rd,555-202-3302,31000
T-1006,Tidewater Phone Repair LLC,Arman Petrosyan,19 Slate Street,555-202-6657,158000
T-1007,Fernhill Pet Supply,Gwen Adair,240 Fernhill Dr,555-203-0090,510000
"""

LICENSES = """license_id,business_name,holder,address,phone
L-31,Harbor Candle Co.,Dana Whitcomb,14 Quill Street,5552014410
L-32,Northside Auto Detailing,Luis Ferrer,880 Mallow Avenue,555 201 7782
L-33,Bluefin Poke,Mei Tanaka,3 Cannery Row,555-201-9034
L-34,Saltbox Mobile Catering,Ray Costa,6 Jetty Way,555-204-5521
L-35,Copper Line Vintage Goods,Samuel Oduya,71 Foundry Road,555-202-3302
L-36,Lantern Street Nails,Kim Vo,412 Lantern St,555-204-8876
"""

MARKETPLACE = """listing_id,shop_name,contact,address,phone,website,orders,avg_price
M-1,HarborCandleCo,Dana W.,,555-201-4410,harborcandle.example,3900,31
M-2,Harbor Wax Outlet,D. Whitcomb,14 Quill St.,,harborcandle.example,1450,22
M-3,copperline.vintage,Sam O.,71 Foundry Rd,,copperlinevintage.example,2100,46
M-4,Saltbox Catering,Ray Costa,,(555) 204-5521,saltboxeats.example,610,240
M-5,Tidewater Fix,Arman P.,,555-202-6657,tidewaterfix.example,900,85
M-6,Fernhill Pets Online,,240 Fernhill Drive,,fernhillpet.example,1200,38
M-7,Orchard Lane Cakes,J. Moreno,9 Birch Ct,555-209-4417,orchardcakes.example,240,55
M-8,Driftwood Decor,,,,,n/a,18
M-9,Quill Street Goods,,14 Quill Street,,,300,19
"""

DELIVERY = """merchant_id,merchant_name,address,phone,orders,avg_price
D-1,Bluefin Poke - Cannery,3 Cannery Row,555-201-9034,21800,24
D-2,Saltbox Kitchen,6 Jetty Way,,1750,42
D-3,Orchard Lane Bakery,52 Orchard Ln,555-202-1188,4100,27
D-4,Lantern Noodle Bar,418 Lantern St,555-207-3000,5200,21
D-5,Ghost Grill,,555-208-1111,-40,19
"""

SOURCES = {
    "registry": ("Taxpayer registry", REGISTRY),
    "license": ("County licences", LICENSES),
    "marketplace": ("Marketplace shops", MARKETPLACE),
    "delivery": ("Delivery app merchants", DELIVERY),
}
