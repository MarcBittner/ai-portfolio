from datetime import date

import pytest
from django.test import Client

from medication_donation import seed, service

FROZEN_TODAY = date(2026, 12, 21)


@pytest.fixture(autouse=True)
def frozen_today(monkeypatch):
    monkeypatch.setattr(service, "today", lambda: FROZEN_TODAY)


@pytest.fixture
def client(db):
    seed.seed_all()
    return Client()
