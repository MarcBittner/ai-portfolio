"""Invented project: one data hall with air handling, chilled water and power monitoring."""

# kind: AI/BI land on a universal input, AO and BO on their own outputs, NET is read over the network.


def pt(tag, name, kind, signal, clause, need=None, protocol=None):
    return {"tag": tag, "name": name, "kind": kind, "signal": signal, "clause": clause, "need": need,
            "protocol": protocol}


def dev(part, signal=None, span=None, protocols=()):
    return {"part": part, "signal": signal, "span": span, "protocols": list(protocols)}


RTD = "10k thermistor"
MA = "4-20 mA"
VDC = "0-10 V"
DRY = "dry contact"
AO = "0-10 V out"
BO = "relay out"

EQUIPMENT = [
    {
        "id": "CRAH-01",
        "title": "Computer room air handler 1, Data Hall A",
        "sequence": [
            ("1.1", "The unit starts when the fan start command is on and runs until the fire alarm relay opens."),
            ("1.2", "Fan speed is modulated to hold underfloor differential pressure at 0.05 inWC"),
            ("1.3", "The chilled water valve is modulated to hold supply air temperature at 68 F."),
            ("1.4", "High return air temperature, high humidity, a dirty filter or water under the unit raises an alarm."),
            ("1.5", "The fan drive reports speed, power and faults over the network."),
        ],
        "points": [
            pt("SF-SS", "Supply fan start/stop", "BO", BO, "1.1"),
            pt("SF-S", "Supply fan status (current switch)", "BI", DRY, "1.1"),
            pt("FA-SD", "Fire alarm shutdown", "BI", DRY, "1.1"),
            pt("SF-SPD", "Supply fan speed command", "AO", AO, "1.2"),
            pt("UF-DP", "Underfloor differential pressure", "AI", MA, "1.2", need=(0.0, 0.25, "inWC")),
            pt("SA-T", "Supply air temperature", "AI", RTD, "1.3", need=(45, 95, "F")),
            pt("CHW-V", "Chilled water valve command", "AO", AO, "1.3"),
            pt("CHW-VF", "Chilled water valve position", "AI", VDC, "1.3", need=(0, 100, "%")),
            pt("RA-T", "Return air temperature", "AI", RTD, "1.4", need=(60, 110, "F")),
            pt("RA-H", "Return air humidity", "AI", MA, "1.4", need=(10, 90, "%RH")),
            pt("FLT-DP", "Filter dirty switch", "BI", DRY, "1.4"),
            pt("LEAK", "Leak detector", "BI", DRY, "1.4"),
            pt("VFD-SPD", "Drive output speed", "NET", "network", "1.5", protocol="Modbus RTU"),
            pt("VFD-KW", "Drive power", "NET", "network", "1.5", protocol="Modbus RTU"),
            pt("VFD-FLT", "Drive fault code", "NET", "network", "1.5", protocol="Modbus RTU"),
        ],
    },
    {
        "id": "CHWP",
        "title": "Chilled water pumps 1 and 2 (lead/standby)",
        "sequence": [
            ("2.1", "The lead pump runs continuously. The standby pump starts if the lead pump fails to prove flow."),
            ("2.2", "Pump speed is modulated to hold loop differential pressure at 18 psi."),
            ("2.3", "Loop supply and return temperatures and flow are trended every minute."),
        ],
        "points": [
            pt("P1-SS", "Pump 1 start/stop", "BO", BO, "2.1"),
            pt("P2-SS", "Pump 2 start/stop", "BO", BO, "2.1"),
            pt("P1-S", "Pump 1 status", "BI", DRY, "2.1"),
            pt("P2-S", "Pump 2 status", "BI", DRY, "2.1"),
            pt("P1-SPD", "Pump 1 speed command", "AO", AO, "2.2"),
            pt("P2-SPD", "Pump 2 speed command", "AO", AO, "2.2"),
            pt("LOOP-DP", "Loop differential pressure", "AI", MA, "2.2", need=(0, 40, "psi")),
            pt("CHWS-T", "Chilled water supply temperature", "AI", RTD, "2.3", need=(36, 70, "F")),
            pt("CHWR-T", "Chilled water return temperature", "AI", RTD, "2.3", need=(42, 85, "F")),
            pt("CHW-FLOW", "Loop flow meter", "NET", "network", "2.3", protocol="BACnet MS/TP"),
        ],
    },
    {
        "id": "PWR-A",
        "title": "Power monitoring, electrical room A (UPS, PDU, meter)",
        "sequence": [
            ("3.1", "UPS on battery, battery runtime and load are alarmed to the operator within 10 seconds."),
            ("3.2", "PDU branch load above 80 percent of rating raises an alarm."),
            ("3.3", "Main breaker position and utility energy are recorded for monthly reporting."),
        ],
        "points": [
            pt("UPS-BATT", "UPS on battery", "NET", "network", "3.1", protocol="SNMP"),
            pt("UPS-RUN", "UPS battery runtime", "NET", "network", "3.1", protocol="SNMP"),
            pt("UPS-LOAD", "UPS load", "NET", "network", "3.1", protocol="SNMP"),
            pt("PDU-BR", "PDU branch circuit load", "NET", "network", "3.2", protocol="Modbus TCP"),
            pt("MAIN-52", "Main breaker position", "BI", DRY, "3.3"),
            pt("MTR-KWH", "Utility meter energy", "NET", "network", "3.3", protocol="Modbus TCP"),
        ],
    },
]

CONTROLLERS = [
    {"model": "DC-8", "label": "Terminal unit controller", "ui": 8, "ao": 2, "bo": 4,
     "protocols": ["BACnet MS/TP"]},
    {"model": "DC-12", "label": "Equipment controller", "ui": 12, "ao": 4, "bo": 4,
     "protocols": ["BACnet/IP", "BACnet MS/TP", "Modbus RTU"]},
    {"model": "DC-24", "label": "Plant controller", "ui": 24, "ao": 8, "bo": 8,
     "protocols": ["BACnet/IP", "BACnet MS/TP", "Modbus RTU"]},
    {"model": "NG-4", "label": "Network gateway with local I/O", "ui": 4, "ao": 0, "bo": 2,
     "protocols": ["BACnet/IP", "Modbus RTU", "Modbus TCP", "SNMP", "MQTT"]},
]


def _temp(part, lo, hi):
    return dev(part, RTD, (lo, hi))


SUBMITTALS = {
    "CRAH-01": {
        "A": {
            "SF-SS": dev("Pilot relay R-10", BO), "SF-S": dev("Current switch CS-2", DRY),
            "FA-SD": dev("Interface relay R-10", DRY), "SF-SPD": dev("Drive analog input", AO),
            "UF-DP": dev("Pressure transmitter PT-500, 0-1.0 inWC", MA, (0.0, 1.0)),
            "SA-T": _temp("Duct sensor TS-D", -20, 150), "CHW-V": dev("Valve actuator VA-35", AO),
            "CHW-VF": dev("Actuator feedback", VDC, (0, 100)), "RA-T": _temp("Duct sensor TS-S", 30, 90),
            "RA-H": dev("Humidity transmitter RH-3", VDC, (0, 100)), "FLT-DP": dev("DP switch PS-1", DRY),
            "VFD-SPD": dev("Fan drive FD-7", protocols=["BACnet MS/TP"]),
            "VFD-KW": dev("Fan drive FD-7", protocols=["BACnet MS/TP"]),
            "VFD-FLT": dev("Fan drive FD-7", protocols=["BACnet MS/TP"]),
        },
        "B": {
            "UF-DP": dev("Pressure transmitter PT-500, 0-0.25 inWC", MA, (0.0, 0.25)),
            "RA-T": _temp("Duct sensor TS-D", -20, 150),
            "RA-H": dev("Humidity transmitter RH-3 (mA)", MA, (0, 100)),
            "LEAK": dev("Spot leak detector LD-1", DRY),
            "VFD-SPD": dev("Fan drive FD-7 with Modbus card", protocols=["Modbus RTU", "BACnet MS/TP"]),
            "VFD-KW": dev("Fan drive FD-7 with Modbus card", protocols=["Modbus RTU", "BACnet MS/TP"]),
            "VFD-FLT": dev("Fan drive FD-7 with Modbus card", protocols=["Modbus RTU", "BACnet MS/TP"]),
        },
    },
    "CHWP": {
        "A": {
            "P1-SS": dev("Pilot relay R-10", BO), "P2-SS": dev("Pilot relay R-10", BO),
            "P1-S": dev("Current switch CS-2", DRY), "P2-S": dev("Current switch CS-2", DRY),
            "P1-SPD": dev("Drive analog input", AO), "P2-SPD": dev("Drive analog input", AO),
            "LOOP-DP": dev("Wet DP transmitter WD-100, 0-250 psi", MA, (0, 250)),
            "CHWS-T": _temp("Immersion sensor TS-W", -20, 240),
            "CHWR-T": _temp("Immersion sensor TS-W", -20, 240),
            "CHW-FLOW": dev("Magnetic flow meter FM-4", protocols=["BACnet MS/TP", "Modbus RTU"]),
        },
        "B": {"LOOP-DP": dev("Wet DP transmitter WD-50, 0-50 psi", MA, (0, 50))},
    },
    "PWR-A": {
        "A": {
            "UPS-BATT": dev("UPS network card NC-1", protocols=["SNMP"]),
            "UPS-RUN": dev("UPS network card NC-1", protocols=["SNMP"]),
            "UPS-LOAD": dev("UPS network card NC-1", protocols=["SNMP"]),
            "PDU-BR": dev("PDU monitor BM-2", protocols=["SNMP"]),
            "MAIN-52": dev("Breaker auxiliary contact", DRY),
            "MTR-KWH": dev("Power meter PM-8", protocols=["Modbus TCP"]),
        },
        "B": {"PDU-BR": dev("PDU monitor BM-2 with TCP module", protocols=["Modbus TCP", "SNMP"])},
    },
}


def equipment(eq_id):
    return next((e for e in EQUIPMENT if e["id"] == eq_id), None)


def submitted(eq_id, rev):
    """A later revision is the earlier one with the vendor's changes applied."""
    out = dict(SUBMITTALS[eq_id]["A"])
    if rev == "B":
        out.update(SUBMITTALS[eq_id]["B"])
    return out
