"""The shared tool set agents draw on. All wells, pads and owners are invented."""

PRESSURE = {"Cedar Run 4": [612, 610, 611, 598, 541, 503, 498]}
VOLUMES = {"CR-4H": {"forecast_mcf": 9200, "actual_mcf": [9100, 9050, 8900, 8100, 7200, 6900, 6850]}}
WORK_ORDERS = {"Cedar Run 4": [("WO-5521", "Separator dump valve replaced", "closed 6 days ago")]}
OWNERS = {"10233": {"name": "R. Hollis", "tax_id": "912-44-7781", "bank": "acct 004417829",
                    "last_check": 1840.25, "this_check": 1402.10, "why": "volume down on CR-4H"}}

TOOLS = {
    "read_pressures": {"label": "Read line pressures (SCADA history)", "writes": False},
    "read_work_orders": {"label": "Read maintenance work orders", "writes": False},
    "decline_calc": {"label": "Production vs forecast (code, not the model)", "writes": False},
    "read_royalty": {"label": "Read owner royalty statement", "writes": False},
    "create_work_order": {"label": "Create a work order", "writes": True},
    "post_salesforce_case": {"label": "Post to a Salesforce case", "writes": True},
    "send_valve_command": {"label": "Send a valve command to the field", "writes": True, "field": True},
}


def pressure_drop_pct(series: list[int]) -> float:
    return round((series[0] - series[-1]) / series[0] * 100, 1)


def shortfall_pct(forecast: int, actual: list[int]) -> float:
    return round((forecast - actual[-1]) / forecast * 100, 1)


def run_tool(name: str) -> str:
    if name == "read_pressures":
        s = PRESSURE["Cedar Run 4"]
        return f"Cedar Run 4 line pressure fell {pressure_drop_pct(s)}% in 7 days ({s[0]} to {s[-1]} psi)."
    if name == "read_work_orders":
        number, what, when = WORK_ORDERS["Cedar Run 4"][0]
        return f"Last work order {number}: {what}, {when}."
    if name == "decline_calc":
        v = VOLUMES["CR-4H"]
        return (f"CR-4H is {shortfall_pct(v['forecast_mcf'], v['actual_mcf'])}% below forecast "
                f"({v['actual_mcf'][-1]} of {v['forecast_mcf']} Mcf per day).")
    if name == "read_royalty":
        o = OWNERS["10233"]
        return (f"Owner 10233 {o['name']}, tax ID {o['tax_id']}, bank {o['bank']}. Check went from "
                f"${o['last_check']:,.2f} to ${o['this_check']:,.2f}: {o['why']}.")
    if name == "create_work_order":
        return "Work order drafted: inspect separator at Cedar Run 4."
    if name == "post_salesforce_case":
        return "Case note drafted for Cedar Run 4."
    return "Valve command sent to Cedar Run 4."
