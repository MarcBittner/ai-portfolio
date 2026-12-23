"""Invented source extracts for one domain: customers and orders, delivered as files."""

CUSTOMERS = [
    # customer_id, full_name, email, tax_id, region, changed_on
    ("C01", "Ana Reyes", "ana.reyes@example.com", "900-11-2001", "west", "2026-01-05"),
    ("C02", "Ben Okafor", "ben.okafor@example.com", "900-11-2002", "east", "2026-01-05"),
    ("C03", "Chi Nguyen", "chi.nguyen@example.com", "900-11-2003", "west", "2026-01-05"),
    ("C04", "Dee Martin", "dee.martin@example.com", "900-11-2004", "central", "2026-01-05"),
    ("C05", "Eli Novak", "eli.novak@example.com", "900-11-2005", "east", "2026-01-05"),
    ("C03", "Chi Nguyen", "chi.nguyen@example.com", "900-11-2003", "central", "2026-03-04"),
]

# order_id, customer_id, order_date, amount, status, updated_at, file
ORDERS = [
    ("O099", "C01", "2026-03-01", "100.00", "paid", "2026-03-01 09:00", "orders_0301.csv"),
    ("O100", "C01", "2026-03-02", "120.00", "paid", "2026-03-02 09:00", "orders_0302.csv"),
    ("O101", "C02", "2026-03-02", "80.00", "paid", "2026-03-02 09:10", "orders_0302.csv"),
    ("O102", "C03", "2026-03-02", "200.00", "paid", "2026-03-02 09:20", "orders_0302.csv"),
    ("O103", "C04", "2026-03-02", "55.00", "paid", "2026-03-02 09:30", "orders_0302.csv"),
    ("O104", "C05", "2026-03-02", "310.00", "paid", "2026-03-02 09:40", "orders_0302.csv"),
    ("O101", "C02", "2026-03-02", "80.00", "paid", "2026-03-02 09:10", "orders_0302_resent.csv"),
    ("O105", "C01", "2026-03-03", "90.00", "paid", "2026-03-03 08:00", "orders_0303.csv"),
    ("O106", "C02", "2026-03-03", "40.00", "paid", "2026-03-03 08:05", "orders_0303.csv"),
    ("O106", "C02", "2026-03-03", "40.00", "cancelled", "2026-03-03 17:00", "orders_0303_updates.csv"),
    ("O107", "C04", "2026-03-03", "-15.00", "paid", "2026-03-03 08:10", "orders_0303.csv"),
    ("O108", "C09", "2026-03-03", "70.00", "paid", "2026-03-03 08:15", "orders_0303.csv"),
    ("O109", "C05", "2026-03-03", "150.00", "paid", "2026-03-03 08:20", "orders_0303.csv"),
    ("O110", "C03", "2026-03-03", "60.00", "paid", "2026-03-03 08:25", "orders_0303.csv"),
]

# What the old nightly stored procedure reported: order_date, region, revenue
LEGACY_REPORT = [
    ("2026-03-01", "west", "100.00"),
    ("2026-03-02", "central", "255.00"),
    ("2026-03-02", "east", "470.00"),
    ("2026-03-02", "west", "120.00"),
    ("2026-03-03", "central", "45.00"),
    ("2026-03-03", "east", "190.00"),
    ("2026-03-03", "west", "90.00"),
]
