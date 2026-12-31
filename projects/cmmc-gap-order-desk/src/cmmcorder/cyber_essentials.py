"""Which of the five Cyber Essentials areas the same evidence can also serve. Our reading of the two documents, not an official mapping."""

AREAS = {
    "Firewalls": "3.13.1 3.13.6",
    "Secure configuration": "3.1.8 3.1.10 3.4.2 3.4.6 3.4.7 3.4.9",
    "Security update management": "3.11.3 3.14.1",
    "User access control": "3.1.1 3.1.2 3.1.5 3.1.6 3.5.1 3.5.2 3.5.3 3.5.7 3.5.6 3.9.2",
    "Malware protection": "3.4.8 3.14.2 3.14.4 3.14.5",
}
AREA_OF = {rid: area for area, ids in AREAS.items() for rid in ids.split()}
