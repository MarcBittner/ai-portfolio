"""A tiny hand-made world: one healthy request, changed by each test."""

import copy

from paidrequests.tables import COLUMNS, Settings

NOW = "2026-12-07 09:00"


def settings(**kw):
    return Settings(as_of=NOW, language_map="es-419=ES-LA\npt-BR=PT-BR", **kw)


def request(n, **kw):
    row = {
        "request_id": f"R-{n}", "submitted_at": "2026-12-04 10:00", "form": "translation",
        "form_version": "4.12", "account_id": "A-1", "contact_email": "office@a1.example",
        "service": "translation", "source_lang": "en", "target_lang": "es-419", "file_mb": "2",
        "needed_by": "2026-12-09 12:00", "quote": "100.00",
    }
    return row | kw


def healthy(n=1, **kw):
    r = request(n, **kw)
    lang = {"es-419": "ES-LA", "pt-BR": "PT-BR"}.get(r["target_lang"], r["target_lang"].upper())
    return {
        "accounts": [{"account_id": "A-1", "name": "Clinic One"}, {"account_id": "A-2", "name": "Clinic Two"}],
        "requests": [r],
        "deals": [{"deal_id": f"D-{n}", "request_id": f"R-{n}", "account_id": r["account_id"],
                   "created_at": "2026-12-04 10:01", "amount": r["quote"]}],
        "payments": [{"payment_id": f"PAY-{n}", "deal_id": f"D-{n}", "amount": r["quote"], "status": "succeeded",
                      "paid_at": "2026-12-04 10:20"}],
        "projects": [{"project_id": f"P-{n}", "external_ref": f"D-{n}", "account_id": r["account_id"],
                      "service": r["service"], "source_lang": "EN", "target_lang": lang,
                      "created_at": "2026-12-04 10:22", "created_by": "sync", "status": "open"}],
        "invoices": [{"invoice_id": f"INV-{n}", "project_id": f"P-{n}", "amount": r["quote"],
                      "created_at": "2026-12-04 10:25"}],
        "emails": [{"email_id": f"E-{n}", "deal_id": f"D-{n}", "to_email": r["contact_email"], "status": "delivered",
                    "sent_at": "2026-12-04 10:23"}],
    }


def lost(n=1, **kw):
    """Paid, and nothing after the payment."""
    w = healthy(n, **kw)
    return w | {"projects": [], "invoices": [], "emails": []}


def join(*worlds):
    out = {t: [] for t in COLUMNS}
    for w in worlds:
        for t, rows in copy.deepcopy(w).items():
            out[t] += [r for r in rows if r not in out[t]]
    return out


def by_hand(n, **kw):
    return {"project_id": f"P-{n}", "external_ref": "", "account_id": "A-1", "service": "translation",
            "source_lang": "EN", "target_lang": "ES-LA", "created_at": "2026-12-04 15:00",
            "created_by": "person", "status": "open"} | kw
