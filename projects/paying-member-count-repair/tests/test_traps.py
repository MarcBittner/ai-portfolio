from memberdesk.stand_in import AnalyticsStandIn

DAY = 86_400_000


def message(insert_id, time, device="d1"):
    return {"event_type": "Membership Started", "user_id": "a", "device_id": device, "time": time, "insert_id": insert_id}


def test_a_retry_with_the_same_insert_id_is_ignored():
    tool = AnalyticsStandIn()
    assert tool.send(message("x", 0), received=0)
    assert not tool.send(message("x", 0), received=1000)
    assert len(tool.kept) == 1


def test_a_fresh_insert_id_for_each_send_protects_nothing():
    tool = AnalyticsStandIn()
    tool.send(message("x", 0), received=0)
    tool.send(message("y", 5000), received=5000)
    assert len(tool.kept) == 2


def test_the_published_rule_is_same_device_within_seven_days():
    tool = AnalyticsStandIn()
    tool.send(message("x", 0), received=0)
    assert tool.send(message("x", 0, device="d2"), received=1000)
    assert not tool.send(message("x", 0), received=7 * DAY)
    assert tool.send(message("x", 0), received=7 * DAY + 1)


def test_an_event_that_arrives_nine_days_late_keeps_its_own_time():
    tool = AnalyticsStandIn()
    assert tool.send(message("x", 0), received=9 * DAY)
    assert tool.kept[0]["time"] == 0 and tool.kept[0]["server_upload_time"] == 9 * DAY
