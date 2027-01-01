"""Every route is closed unless it is registered as public; the matched route decides."""

import pytest


@pytest.fixture(autouse=True)
def _django(app_url):
    pass


def routes():
    from fairturn.urls import urlpatterns

    return {pattern.name: str(pattern.pattern) for pattern in urlpatterns}


def test_every_route_is_listed():
    from fairturn.access import PROTECTED, PUBLIC

    assert set(routes()) == PUBLIC | PROTECTED
    assert not PUBLIC & PROTECTED


def variants(path):
    last = path.rstrip("/")[-1]
    return [
        path,
        path[:-1] + f"%{ord(last):02x}" if not path.endswith("/") else path[:-2] + f"%{ord(last):02x}/",
        "/" + path,
        path.upper(),
        path + "/",
    ]


@pytest.mark.parametrize("method", ["GET", "POST"])
def test_protected_routes_stay_closed_signed_out(stack, method):
    from fairturn.access import PROTECTED

    for name in PROTECTED:
        for path in variants("/" + routes()[name]):
            status, raw, _ = stack.call(method, path, {"query": "{ pupils { fullName } }"} if method == "POST" else None)
            assert status in (401, 403, 404, 405), (method, path, status)
            assert b"fullName" not in raw


def test_a_forged_district_key_is_refused(stack):
    status, _, _ = stack.call("POST", "/graphql", {"query": "{ pupils { fullName } }"},
                              {"Authorization": "District eyJkIjoxfQ:forged"})
    assert status == 401


def test_health_and_bad_input(stack):
    assert stack.call("GET", "/health")[0] == 200
    assert stack.json("POST", "/api/runs", {"setting": "drop table"})[0] == 422
    assert stack.json("GET", "/api/runs/nothing-here")[0] == 404
