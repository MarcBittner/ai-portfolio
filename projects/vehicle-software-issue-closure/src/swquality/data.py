"""Invented sample vehicle programme."""

RELEASE = {"name": "Powertrain software package 4.7", "build": "4.7.0", "drive_date": "2026-03-20"}
TODAY = "2026-03-09"


def _run(run_id, build, setup, values, date):
    return {"id": run_id, "build": build, "setup": setup, "values": values, "date": date}


def issues():
    return [
        {
            "id": "PWT-104", "title": "Torque drops out during a full-load upshift", "severity": "S2",
            "system": "Inverter control", "source": "Supplier software", "owner": "Controls", "opened": "2026-01-28",
            "symptom": "Rear axle torque falls to zero for about 180 ms on the 3 to 4 shift.",
            "reproduce": "Full throttle from 60 km/h in Track mode, battery above 50 %.",
            "containment": "Shift torque limited to 85 % on test vehicles.",
            "root_cause": "Inverter firmware timed out waiting for the gearbox torque release message.",
            "corrective_action": "Supplier widened the timeout and added a fallback ramp in build 4.7.0.",
            "seen_before": "PWT-061",
            "criteria": [{"id": "gap", "label": "Torque gap", "unit": "ms", "max": 60},
                         {"id": "jerk", "label": "Peak jerk", "unit": "m/s3", "max": 12}],
            "objective": "Show the upshift keeps torque within limits at full load.",
            "runs": [_run("RUN-311", "4.6.2", "Vehicle", {"gap": 42, "jerk": 9}, "2026-02-18")],
            "regression": [{"name": "Launch control start", "result": None},
                           {"name": "Gearbox limp-home entry", "result": "pass"}],
            "limitation": "", "status": "Validation",
        },
        {
            "id": "CAL-117", "title": "Pedal response feels delayed after a cold start", "severity": "S3",
            "system": "Vehicle control unit", "source": "In-house calibration", "owner": "Calibration",
            "opened": "2026-02-11",
            "symptom": "Pedal to torque delay of 250 ms for the first two minutes below 0 C.",
            "reproduce": "Soak at -10 C overnight, drive within one minute of start.",
            "containment": "Drivers told to allow a two minute warm-up.",
            "root_cause": "Cold torque filter map stays active too long.",
            "corrective_action": "",
            "seen_before": "",
            "criteria": [{"id": "delay", "label": "Pedal delay", "unit": "ms", "max": 120}],
            "objective": "Show pedal response is normal within 30 s of a cold start.",
            "runs": [],
            "regression": [{"name": "Traction control on ice", "result": None}],
            "limitation": "", "status": "Investigation",
        },
        {
            "id": "NET-109", "title": "Cluster shows the old drive mode after a CAN bus-off", "severity": "S2",
            "system": "Instrument cluster", "source": "Supplier software", "owner": "Systems", "opened": "2026-02-02",
            "symptom": "Display keeps the previous drive mode after the powertrain bus recovers.",
            "reproduce": "Short CAN-H to ground for 500 ms on the bench, then release.",
            "containment": "Bench and test vehicles checked before each drive.",
            "root_cause": "Cluster did not mark the mode signal invalid on message timeout.",
            "corrective_action": "Timeout handling added in build 4.7.0.",
            "seen_before": "",
            "criteria": [{"id": "stale", "label": "Stale display time", "unit": "ms", "max": 500}],
            "objective": "Show the cluster flags a lost signal and recovers.",
            "runs": [_run("RUN-340", "4.7.0", "Bench", {"stale": 310}, "2026-03-02")],
            "regression": [{"name": "Warning lamp self-check", "result": "pass"}],
            "limitation": "", "status": "Closed",
        },
        {
            "id": "DIA-121", "title": "Charge warning lamp flickers once", "severity": "S4",
            "system": "Diagnostics", "source": "Field report", "owner": "", "opened": "2026-03-04",
            "symptom": "Lamp seen to flash once during a validation drive.", "reproduce": "", "containment": "",
            "root_cause": "", "corrective_action": "", "seen_before": "", "criteria": [], "objective": "",
            "runs": [], "regression": [], "limitation": "", "status": "New",
        },
    ]
