"""Three invented incidents on one invented security-training send pipeline."""

from dataclasses import dataclass

from .sim import Settings, Traffic


@dataclass(frozen=True)
class Incident:
    id: str
    title: str
    ticket: str
    ticket_minute: int
    queue: str
    function: str
    table: str
    change: str
    settings: Settings
    traffic: Traffic


def _settings(**over) -> Settings:
    base = {
        "reserved_concurrency": 30,
        "batch_size": 10,
        "function_timeout_s": 60,
        "visibility_timeout_s": 360,
        "table_write_units": 500,
        "max_receive_count": 5,
    }
    return Settings(**{**base, **over})


INCIDENTS = [
    Incident(
        id="late-campaign",
        title="Campaign emails arrive late",
        ticket="An admin reports that a 9:00 phishing simulation is still arriving half an hour later.",
        ticket_minute=34,
        queue="campaign-send",
        function="campaign-sender",
        table="send-results",
        change="A large campaign launched at minute 10. No release.",
        settings=_settings(reserved_concurrency=5),
        traffic=Traffic(base_per_min=600, spike_per_min=6000, spike_start=10, spike_end=20, batch_seconds=2.0),
    ),
    Incident(
        id="double-reminder",
        title="Learners get the same reminder twice",
        ticket="Learners report receiving each training reminder two or more times.",
        ticket_minute=41,
        queue="training-reminder",
        function="reminder-sender",
        table="reminder-log",
        change="A release at minute 15 made each batch take 45 s instead of 4 s.",
        settings=_settings(reserved_concurrency=20, visibility_timeout_s=30),
        traffic=Traffic(
            base_per_min=200,
            spike_per_min=200,
            spike_start=0,
            spike_end=0,
            batch_seconds=4.0,
            release_minute=15,
            release_batch_seconds=45.0,
        ),
    ),
    Incident(
        id="missing-clicks",
        title="Click results are missing from reports",
        ticket="An admin says the campaign report shows far fewer clicks than the mail logs.",
        ticket_minute=48,
        queue="click-events",
        function="click-recorder",
        table="click-results",
        change="A click spike from minute 12 to 30. No release.",
        settings=_settings(table_write_units=40, max_receive_count=3),
        traffic=Traffic(base_per_min=600, spike_per_min=9000, spike_start=12, spike_end=30, batch_seconds=1.0),
    ),
]

BY_ID = {i.id: i for i in INCIDENTS}
