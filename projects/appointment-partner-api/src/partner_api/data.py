"""Fictional businesses, partner apps and the scope catalogue."""

SCOPES = {
    "appointments:read": "See the appointment book",
    "appointments:write": "Cancel or change appointments",
    "clients:read": "See client names",
    "clients.contact:read": "See client email and phone",
    "sales:read": "See sales totals",
    "staff:read": "See staff names and roles",
}

APPS = {
    "reminder-bot": {
        "name": "Reminder Bot",
        "pitch": "Texts each client a reminder the day before their appointment.",
        "requested": ["appointments:read", "appointments:write", "clients:read",
                      "clients.contact:read", "sales:read"],
    },
    "revenue-board": {
        "name": "Revenue Board",
        "pitch": "A dashboard of daily sales totals for the owner.",
        "requested": ["sales:read"],
    },
    "front-desk-kiosk": {
        "name": "Front Desk Kiosk",
        "pitch": "Shows today's appointments with client names and lets the desk cancel one.",
        "requested": ["appointments:read", "appointments:write", "clients:read", "staff:read"],
    },
}

SERVICES = ["Haircut", "Colour", "Facial", "Massage", "Brow shape", "Manicure"]


def _business(prefix: str, name: str, clients: list[str], staff: list[str]) -> dict:
    cl = [{"id": f"{prefix}-c{i}", "firstName": n, "email": f"{n.lower()}@example.com",
           "phone": f"555-01{i:02d}"} for i, n in enumerate(clients, 1)]
    st = [{"id": f"{prefix}-s{i}", "name": n, "role": "stylist" if i % 2 else "therapist"}
          for i, n in enumerate(staff, 1)]
    appts = [{"id": f"{prefix}-a{i}", "startsAt": f"2030-03-{1 + i // 4:02d}T{9 + i % 8:02d}:00",
              "service": SERVICES[i % len(SERVICES)], "status": "booked",
              "client_id": cl[i % len(cl)]["id"], "staff_id": st[i % len(st)]["id"]}
             for i in range(1, 13)]
    sales = [{"id": f"{prefix}-t{i}", "day": f"2030-02-{20 + i:02d}", "total": 640 + 85 * i}
             for i in range(1, 8)]
    return {"id": prefix, "name": name, "clients": cl, "staff": st,
            "appointments": appts, "sales": sales}


def businesses() -> dict:
    return {
        "fern": _business("fern", "Fern & Foam Salon",
                          ["Ada", "Bo", "Cleo", "Dev", "Esme"], ["Rin", "Sol", "Tess"]),
        "harbor": _business("harbor", "Harbor Light Spa",
                            ["Ivo", "June", "Kai", "Lux"], ["Mara", "Nico"]),
    }


CAPABILITIES = {
    "read-appointments": ("Query appointments with GraphQL", ["appointment", "book", "schedule", "calendar"]),
    "cancel-appointment": ("Cancel an appointment (cancelAppointment mutation)", ["cancel"]),
    "appointment-webhooks": ("Signed webhooks when an appointment changes", ["notify", "webhook", "notified", "event", "when a"]),
    "sales-totals": ("Daily sales totals", ["sales", "revenue", "totals"]),
    "audit-export": ("Audit trail of every app call", ["audit", "who accessed", "log"]),
}

GAPS = {
    "online-booking": {"title": "createAppointment mutation with slot holds", "words": ["create", "new booking", "book on", "reserve"],
                       "asking": 7, "weeks": 6, "risk": "double booking under concurrent writes"},
    "bulk-export": {"title": "Asynchronous bulk export for multi-location groups", "words": ["export", "bulk", "all locations", "warehouse", "nightly"],
                    "asking": 4, "weeks": 4, "risk": "large reads competing with live front-desk traffic"},
    "sandbox-tenant": {"title": "Self-serve sandbox business with seeded data", "words": ["sandbox", "test account", "try", "staging"],
                       "asking": 9, "weeks": 3, "risk": "abuse of free tenants"},
    "memberships": {"title": "Memberships and packages in the schema", "words": ["membership", "package", "subscription", "loyalty"],
                    "asking": 3, "weeks": 5, "risk": "billing rules differ by business"},
}

SAMPLE_REQUESTS = [
    "We want our website widget to create a new booking directly in the salon's calendar.",
    "Can we get notified when a client cancels so we can offer the slot to the waitlist?",
    "Our franchise group needs a nightly export of all locations into our warehouse.",
    "Is there a test account we can try against before a salon installs us?",
]
