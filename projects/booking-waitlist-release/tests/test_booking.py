import json
from concurrent.futures import ThreadPoolExecutor

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from booking import seed, services
from booking.models import Booking, ClassSession


@pytest.fixture
def sample(transactional_db):
    seed.reset()


def session(release, title):
    return ClassSession.objects.get(release=release, title=title)


def person(name, seats=1, **extra):
    return {"name": name, "email": f"{name.lower()}@example.org", "seats": seats, **extra}


def post(client, url, data):
    return client.post(url, json.dumps(data), content_type="application/json")


def test_before_release_oversells_because_it_counts_bookings(sample):
    breath = session("before", "Sunrise breathwork")
    services.book("before", breath.id, person("Rae", 3))
    assert services.seats_booked(breath) == 10
    assert breath.capacity == 8


def test_after_release_counts_seats_and_waitlists_the_overflow(sample):
    breath = session("after", "Sunrise breathwork")
    assert services.book("after", breath.id, person("Rae", 3)).status == Booking.WAITLISTED
    assert services.seats_booked(breath) == 7


def test_full_class_is_a_dead_end_before_and_a_waitlist_after(sample):
    with pytest.raises(services.Refused, match="full"):
        services.book("before", session("before", "Cold plunge intro").id, person("Rae"))
    assert services.book("after", session("after", "Cold plunge intro").id, person("Rae")).status == Booking.WAITLISTED


def test_cancel_promotes_the_first_waiting_party_that_fits(sample):
    plunge = session("after", "Cold plunge intro")
    services.book("after", plunge.id, person("Pair", 2))
    services.book("after", plunge.id, person("Solo", 1))
    _, promoted = services.cancel("after", plunge.bookings.get(name="Ines").id)
    assert [p.name for p in promoted] == ["Solo"]
    assert plunge.bookings.get(name="Pair").status == Booking.WAITLISTED
    assert services.seats_booked(plunge) == plunge.capacity


def test_expired_promo_field_blocks_bookings_before_and_is_ignored_after(sample):
    with pytest.raises(services.Refused, match="expired"):
        services.book("before", session("before", "Mobility basics").id, person("Rae", promo_code="SPRING"))
    after = session("after", "Mobility basics")
    assert services.book("after", after.id, person("Rae", promo_code="SPRING")).status == Booking.BOOKED


def test_same_email_cannot_hold_two_places(sample):
    mobility = session("after", "Mobility basics")
    services.book("after", mobility.id, person("Rae"))
    with pytest.raises(services.Refused, match="already"):
        services.book("after", mobility.id, person("Rae"))


def test_simultaneous_bookings_never_oversell(sample):
    mobility = session("after", "Mobility basics")

    def attempt(n):
        try:
            return services.book("after", mobility.id, person(f"P{n}")).status
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=8) as pool:
        statuses = list(pool.map(attempt, range(16)))
    assert services.seats_booked(mobility) == mobility.capacity
    assert statuses.count(Booking.WAITLISTED) == 16 - (mobility.capacity - 3)


def test_release_migration_keeps_existing_bookings(transactional_db):
    try:
        executor = MigrationExecutor(connection)
        executor.migrate([("booking", "0001_initial")])
        old = executor.loader.project_state([("booking", "0001_initial")]).apps
        klass = old.get_model("booking", "ClassSession").objects.create(
            release="after", title="T", when="Mon", coach="C", capacity=5
        )
        old.get_model("booking", "Booking").objects.create(session=klass, name="Ana", email="ana@example.org")
    finally:
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
    assert Booking.objects.get(name="Ana").status == Booking.BOOKED


def test_api_books_cancels_and_reports_who_moved_up(sample, client):
    evening = session("after", "Evening yin yoga")
    hana = evening.bookings.get(name="Hana")
    response = post(client, f"/api/after/bookings/{hana.id}/cancel", {})
    assert response.json() == {"cancelled": "Hana", "promoted": ["Milo"]}
    listed = client.get("/api/after/sessions").json()["sessions"]
    assert "example.com" not in json.dumps(listed)
    assert post(client, f"/api/after/sessions/{evening.id}/bookings", person("Rae", 9)).status_code == 409
    assert client.post("/api/reset", {"a": "b"}).status_code == 409
    assert client.get("/api/other/sessions").status_code == 404
