"""Synthetic partners, customers and bookings."""

PARTNERS = {
    "bank": {"name": "Bank rewards travel portal", "languages": ["en", "es"], "refund_auto_limit": 500, "points_limit": 50000},
    "airline": {"name": "Airline help desk", "languages": ["en", "fr", "pt"], "refund_auto_limit": 300, "points_limit": 20000},
}

LANGUAGES = {"en": "English", "es": "Spanish", "fr": "French", "pt": "Portuguese"}

CUSTOMERS = {
    "ana": {"email": "ana@example.com"},
    "ben": {"email": "ben@example.com"},
    "caro": {"email": "caro@example.com"},
}

BOOKINGS = {
    "TR-1001": {"owner": "ana", "trip": "Los Angeles to Lisbon", "date": "2027-03-04", "fare": 420, "card": "4111 1111 1111 1111", "passport": "X4821077"},
    "TR-1002": {"owner": "ana", "trip": "Lisbon hotel, 4 nights", "date": "2027-03-05", "fare": 1280, "card": "4111 1111 1111 1111", "passport": "X4821077"},
    "TR-2001": {"owner": "ben", "trip": "Miami to Bogota", "date": "2027-02-11", "fare": 260, "card": "5500 0000 0000 0004", "passport": "K9917342"},
    "TR-3001": {"owner": "caro", "trip": "Montreal to Paris", "date": "2027-04-20", "fare": 390, "card": "3400 000000 00009", "passport": "P5530918"},
}
