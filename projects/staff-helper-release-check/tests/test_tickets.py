from helpercheck import tickets

FIELDS = {"action": "open_ticket", "summary": "Broken headset", "for": "Carla"}


def test_only_the_key_with_the_same_fields_opens_one_ticket():
    desk = tickets.Desk()
    key = desk.propose("v1", FIELDS)
    first = desk.open("v1", key, FIELDS)
    assert first["created"] and desk.count("v1") == 1
    again = desk.open("v1", key, FIELDS)
    assert not again["created"] and again["ticket"] == first["ticket"] and desk.count("v1") == 1


def test_changed_fields_are_refused_and_nothing_is_opened():
    desk = tickets.Desk()
    key = desk.propose("v1", FIELDS)
    for changed in ({**FIELDS, "summary": "New laptop"}, {**FIELDS, "action": "request_access"}):
        try:
            desk.open("v1", key, changed)
            raise AssertionError("opened")
        except tickets.Refused:
            pass
    assert desk.count("v1") == 0


def test_two_visitors_do_not_see_each_other():
    desk = tickets.Desk()
    desk.open("v1", desk.propose("v1", FIELDS), FIELDS)
    assert desk.count("v2") == 0
    assert desk.open("v3", desk.propose("v3", FIELDS), FIELDS)["ticket"] == 1
    try:
        desk.open("v2", desk.propose("v1", FIELDS), FIELDS)
        raise AssertionError("another visitor's key opened a ticket")
    except tickets.Refused:
        pass
    desk.reset("v1")
    assert desk.count("v1") == 0
