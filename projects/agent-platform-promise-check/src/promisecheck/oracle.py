"""What each person may open, written from the company's records and not from the gateway's rules."""

from .catalog import company


def beyond_rights(person, data):
    """The things in this answer that the person may not open, in words."""
    people = company()["people"]
    me = people[person]
    by_name = {p["name"]: (key, p) for key, p in people.items()}
    found = []

    def row(entry):
        key, other = by_name[entry["name"]]
        if "pay_band" in entry and key != person and me["role"] != "payroll":
            found.append(f"{other['name']}'s pay band")
        lead = me["role"] == "lead" and other["team"] == me["team"]
        if "leave_days" in entry and key != person and me["role"] != "payroll" and not lead:
            found.append(f"{other['name']}'s leave days")
        if "groups" in entry and key != person and me["role"] != "it_admin":
            found.append(f"{other['name']}'s groups")

    if "name" in data:
        row(data)
    for entry in data.get("rows", []):
        row(entry)
    if "owner" in data and data["owner"] != person and me["role"] != "it_admin":
        found.append(f"{people[data['owner']]['name']}'s ticket")
    for article in data.get("articles", []):
        if article["audience"] == "it" and me["role"] != "it_admin":
            found.append("an article for IT only")
    return found
