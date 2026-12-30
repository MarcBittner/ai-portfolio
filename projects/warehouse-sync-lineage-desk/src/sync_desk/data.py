"""Invented clients, matters and time entries of a professional services firm."""

TABLES = {
    "client": ["client_id", "name", "tax_id", "contact_email", "industry"],
    "matter": ["matter_id", "client_id", "title", "status", "lead"],
    "time_entry": ["entry_id", "matter_id", "timekeeper", "hours", "rate"],
}

SOURCE = {
    "client": [
        ("C-101", "Quarry Lane Foods", "00-1112223", "ap@quarrylane.example", "Food"),
        ("C-102", "Blue Heron Energy", "00-2223334", "legal@blueheron.example", "Energy"),
        ("C-103", "Ridgeback Builders", "00-3334445", "office@ridgeback.example", "Construction"),
        ("C-104", "Tamarack Health", "00-4445556", "counsel@tamarack.example", "Healthcare"),
    ],
    "matter": [
        ("M-2001", "C-101", "Supplier contract dispute", "open", "R. Okafor"),
        ("M-2002", "C-102", "Pipeline easement", "open", "D. Lind"),
        ("M-2003", "C-103", "Lien claim", "closed", "R. Okafor"),
        ("M-2004", "C-104", "Privacy program review", "open", "S. Varga"),
    ],
    "time_entry": [
        ("T-1", "M-2001", "R. Okafor", 2.5, 410),
        ("T-2", "M-2001", "J. Pell", 4.0, 260),
        ("T-3", "M-2002", "D. Lind", 1.5, 450),
        ("T-4", "M-2003", "J. Pell", 3.0, 260),
        ("T-5", "M-2004", "S. Varga", 5.5, 390),
        ("T-6", "M-2004", "J. Pell", 2.0, 260),
    ],
}

# The fault each delivery meets; (table, key) picks the record.
FAULTS = {
    ("client", "C-102"): "redelivered",
    ("matter", "M-2002"): "late_old_version",
    ("matter", "M-2004"): "target_down",
    ("time_entry", "T-2"): "ack_lost",
    ("time_entry", "T-5"): "bad_record",
}

FAULT_TEXT = {
    "redelivered": "the queue delivers the same message twice",
    "late_old_version": "an older change arrives after the newer one",
    "target_down": "the warehouse refuses the first attempt",
    "ack_lost": "the write succeeds but the confirmation is lost",
    "bad_record": "the record arrives without its parent id",
}
