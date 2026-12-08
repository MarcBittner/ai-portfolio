"""Fictional equipment manuals. Each section is one retrievable unit; `actions` are what the section
recommends (mutating ones need operator approval)."""
from __future__ import annotations

DOCS = {
    "CDU-100": "Coolant distribution unit CDU-100",
    "UPS-500": "Modular UPS UPS-500",
    "CRAH-50": "Air handler CRAH-50",
    "CH-200": "Water-cooled chiller CH-200",
    "GEN-2000": "Standby generator GEN-2000",
    "SITE-OPS": "Site operations runbook",
}


def _a(kind: str, title: str, mutating: bool) -> dict:
    return {"kind": kind, "title": title, "mutating": mutating}


SECTIONS: list[dict] = [
    {"doc": "CDU-100", "sec": "3.1", "title": "Operating limits",
     "text": "Secondary loop differential pressure must stay between 150 and 220 kPa. Flow must be at least "
             "780 L/min at the commissioned pump speed of 62 percent. Secondary supply temperature limit is 35 C.",
     "actions": []},
    {"doc": "CDU-100", "sec": "4.1", "title": "Low differential pressure with falling flow",
     "text": "Low differential pressure together with falling flow and a lower pump speed command points to the "
             "pump speed setpoint. A pump below 55 percent cannot hold 150 kPa at design flow. Check the "
             "configuration change log for a recent setpoint change and compare with the commissioned value of "
             "62 percent. A setpoint changed during a commissioning step is reverted to the commissioned value.",
     "actions": [_a("revert_setpoint", "Revert the pump speed setpoint to the commissioned value (62 %)", True),
                 _a("log_change", "Record the revert against the commissioning step in the change log", False)]},
    {"doc": "CDU-100", "sec": "4.2", "title": "Pump trip or cavitation",
     "text": "Pump trip, motor current above rating or cavitation noise with unchanged pump speed command: "
             "stop the pump, inspect the strainer and the suction valve, and open a corrective work order.",
     "actions": [_a("open_workorder", "Open a corrective work order for the pump", True)]},
    {"doc": "CDU-100", "sec": "5.1", "title": "Secondary supply temperature high",
     "text": "Supply temperature above 35 C with normal flow: check the facility water temperature feeding the "
             "heat exchanger and the heat exchanger approach.",
     "actions": [_a("check_facility_water", "Check facility water supply temperature", False)]},
    {"doc": "UPS-500", "sec": "3.1", "title": "Operating limits",
     "text": "Load must stay at or below 90 percent of rated capacity to keep N+1 redundancy. Battery "
             "temperature limit is 30 C. Input voltage window is 456 to 504 V.",
     "actions": []},
    {"doc": "UPS-500", "sec": "4.1", "title": "Load above 90 percent: capacity saturation",
     "text": "Load above 90 percent removes the N+1 margin. During commissioning the load rises in steps each "
             "time a row is energised. Hold the next energisation step until load is back under 85 percent. "
             "Move load to the other UPS only with the transfer procedure. Never bypass the UPS to relieve load.",
     "actions": [_a("hold_commissioning_step", "Hold the next row energisation step", True),
                 _a("rebalance_load", "Rebalance rows to the partner UPS using the transfer procedure", True)]},
    {"doc": "UPS-500", "sec": "4.2", "title": "Battery temperature high",
     "text": "Battery cabinet temperature above 30 C with normal load: check the room cooling and the battery "
             "cabinet fans. A string with rising temperature and falling float voltage is a failing string.",
     "actions": [_a("open_workorder", "Open a work order for the battery cabinet", True)]},
    {"doc": "UPS-500", "sec": "4.3", "title": "Input voltage out of range",
     "text": "Input voltage outside 456 to 504 V: the UPS transfers to battery. Check the upstream switchgear "
             "and the utility feed before the battery is exhausted.",
     "actions": [_a("check_switchgear", "Check upstream switchgear", False)]},
    {"doc": "CRAH-50", "sec": "3.1", "title": "Operating limits",
     "text": "Supply air temperature must stay between 18 and 25 C. Fan speed range is 20 to 100 percent. "
             "Chilled water inlet temperature must not exceed 9 C.",
     "actions": []},
    {"doc": "CRAH-50", "sec": "4.1", "title": "Supply air high with chilled water valve fully open",
     "text": "Supply air above limit while the chilled water valve is at 100 percent and the fan is normal: the "
             "unit is not the cause. If the chilled water inlet temperature is above 9 C the loss is upstream, "
             "a chiller trip or a loss of chilled water supply. Do not tune the unit. Check the plant for a "
             "tripped chiller and start the standby chiller through the plant controller.",
     "actions": [_a("start_standby_chiller", "Start the standby chiller through the plant controller", True),
                 _a("check_trip_log", "Read the tripped chiller's trip log", False)]},
    {"doc": "CRAH-50", "sec": "4.2", "title": "Filter differential pressure high",
     "text": "Filter differential pressure above 250 Pa with rising fan speed and slowly rising supply air: "
             "replace the filters at the next maintenance window.",
     "actions": [_a("open_workorder", "Open a filter replacement work order", True)]},
    {"doc": "CRAH-50", "sec": "4.3", "title": "Fan fault",
     "text": "Fan speed feedback at zero with a command above 20 percent: fan or drive fault. Reset the drive "
             "once, then isolate the unit.",
     "actions": [_a("open_workorder", "Open a drive fault work order", True)]},
    {"doc": "CH-200", "sec": "3.1", "title": "Operating limits",
     "text": "Chilled water supply must stay between 5.5 and 7.2 C. Condenser approach limit is 5.0 C. "
             "Efficiency limit is 0.65 kW per ton of cooling.",
     "actions": []},
    {"doc": "CH-200", "sec": "4.1", "title": "Condenser approach rising with efficiency loss: fouling",
     "text": "A slow rise of the condenser approach temperature and of kW per ton over hours or days, with "
             "condenser water flow unchanged and no operator event, is tube fouling. Chilled water supply "
             "creeps above 7.2 C last. Schedule tube cleaning and cap the chiller load at 80 percent until "
             "the cleaning is done.",
     "actions": [_a("schedule_cleaning", "Schedule condenser tube cleaning (work order)", True),
                 _a("cap_load", "Cap the chiller load at 80 percent until cleaned", True)]},
    {"doc": "CH-200", "sec": "4.2", "title": "Low condenser water flow",
     "text": "Abrupt fall of condenser water flow with high condenser pressure: check the condenser pump, "
             "strainer and valve positions.",
     "actions": [_a("open_workorder", "Open a work order for the condenser pump", True)]},
    {"doc": "CH-200", "sec": "6.1", "title": "Chiller trip and standby start",
     "text": "A chiller that trips on high condenser pressure stays locked out until reset on site. Start the "
             "standby chiller to restore chilled water supply and read the trip log before any reset.",
     "actions": [_a("start_standby_chiller", "Start the standby chiller", True)]},
    {"doc": "GEN-2000", "sec": "3.1", "title": "Operating limits",
     "text": "Steady-state exhaust temperature limit is 450 C. Coolant temperature limit is 95 C.",
     "actions": []},
    {"doc": "GEN-2000", "sec": "4.1", "title": "Exhaust temperature high outside a test",
     "text": "Exhaust above 450 C with no scheduled test: reduce load and stop the set if it does not fall "
             "within five minutes.",
     "actions": [_a("shed_load", "Shed generator load", True)]},
    {"doc": "GEN-2000", "sec": "5.2", "title": "Load-bank test: expected exhaust temperature and alarms",
     "text": "During a scheduled load-bank test exhaust temperature up to 480 C is expected for the length of "
             "the work order. Exhaust and load alarms inside the work order window are expected. Take no "
             "action on them. An alarm outside the window, or above 480 C, is a real fault.",
     "actions": []},
    {"doc": "SITE-OPS", "sec": "2.1", "title": "Commissioning change control",
     "text": "Every setpoint or configuration change during commissioning is logged against its step. "
             "Unlogged changes are reverted.",
     "actions": []},
    {"doc": "SITE-OPS", "sec": "3.2", "title": "Sensor plausibility: single-sample spikes",
     "text": "A temperature sensor cannot change faster than 2 C per minute. A single-sample jump beyond that "
             "rate while neighbouring sensors, power and cooling are unchanged is a sensor fault, not a room "
             "condition. Take no operational action; flag the sensor for calibration at the next window.",
     "actions": []},
    {"doc": "SITE-OPS", "sec": "4.1", "title": "Alarms during planned work",
     "text": "Alarms that fall inside an approved work order window and inside the work order's expected "
             "range are acknowledged without action.",
     "actions": []},
]

for _s in SECTIONS:
    _s["id"] = f"{_s['doc']}/{_s['sec']}"
BY_ID = {s["id"]: s for s in SECTIONS}
