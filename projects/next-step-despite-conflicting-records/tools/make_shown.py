"""Writes the six firms the page shows. They are outside both counted sets."""

from __future__ import annotations

import datetime as dt
import json

from make_data import HERE, IMPORT_NIGHT, ROOT, World, write_json

d = dt.date


def build() -> dict:
    w = World(1, json.loads((HERE / "phrasings_a.json").read_text()), "0")
    made = d(2026, 8, 18)

    def firm(name, domain, employees, **kw):
        return w.account(name, employees, domain, **kw)

    def known(p, when=made):
        w.hub(p, "hs_buying_role", "DECISION_MAKER", when, "CRM_UI")

    halvern = firm("Halvern Castings", "halvern-castings.example", 310)
    tom = w.person(halvern, "Maintenance manager", "Tom", "Becker")
    priya = w.person(halvern, "Operations lead", "Priya", "Raman")
    opp = w.opportunity(halvern, tom, made)
    opp["Amount"] = 14000
    known(tom)
    w.call(d(2026, 12, 9), [(None, "Thanks for the time, I wanted to talk about the price."),
                            (tom, "Our planner still keeps it all in a spreadsheet."),
                            (tom, "Priya Raman has taken this over from me.")])
    w.imported(tom, "hs_buying_role", "DECISION_MAKER", d(2026, 9, 3))

    corbel = firm("Corbel Bottling", "corbel-bottling.example", 180)
    dana = w.person(corbel, "Plant engineer", "Dana", "Ortiz")
    w.opportunity(corbel, dana, made)["Amount"] = 9500
    known(dana)
    w.hub(dana, "preferred_channel", "Email", d(2026, 9, 29), "FORM")
    w.call(d(2026, 11, 18), [(None, "Shall I send the summary over?"), (dana, "Please don't send me any more e-mail.")])
    w.imported(dana, "hs_email_optout", "false", None)

    group = firm("Tessary Group", "tessary.example", 4200, owner="005B")
    plant = firm("Tessary Foods", "tessary.example", 240, parent=group["Id"])
    sam = w.person(plant, "Plant manager", "Sam", "Okafor")
    w.opportunity(plant, sam, made)["Amount"] = 18500
    known(sam)
    w.hub(sam, "numemployees", "240", d(2026, 9, 28), "FORM")
    w.call(d(2026, 12, 2), [(None, "Is this a purchase for your site?"), (sam, "Head office buys this, not our plant.")])

    ostrander = firm("Ostrander Gear Works", "ostrander.example", 520)
    lena = w.person(ostrander, "Maintenance manager", "Lena", "Voss")
    mark = w.person(ostrander, "Reliability engineer", "Mark", "Engel")
    o4 = w.opportunity(ostrander, lena, made)
    o4["Amount"] = 26000
    known(lena)
    w.call(d(2026, 10, 14), [(None, "Who should I follow up with?"), (lena, "You want Mark now, this is with Mark.")])
    w.sf_opp_change(o4, "ContactId", lena["Id"], d(2026, 12, 4), by="005B")

    lindqvist = firm("Lindqvist Packaging", "lindqvist.example", 150)
    rosa = w.person(lindqvist, "Maintenance planner", "Rosa", "Delgado")
    w.opportunity(lindqvist, rosa, made)["Amount"] = 9500
    known(rosa)
    w.call(d(2026, 12, 3), [(rosa, "Can it plan two shift calendars?"),
                            (None, "I will find out and come back to you."),
                            (rosa, "I might be moving to another team.")])

    marrow = firm("Marrow Plastics", "marrow-works.example", 260)
    firm("Marrow Tooling", "marrow-works.example", 70)
    ines = w.person(marrow, "Operations lead", "Ines", "Holm")
    w.opportunity(marrow, ines, made)["Amount"] = 14000
    known(ines)
    stranger = {"Id": "x-kai", "FirstName": "Kai", "LastName": "Norr", "Email": "kai.norr@marrow-works.example"}
    w.call(d(2026, 12, 8), [(None, "Thanks for joining."), (stranger, "We went with a different product.")])

    assert IMPORT_NIGHT.date() < d(2026, 12, 14)
    return w.exports()


if __name__ == "__main__":
    for system, data in build().items():
        write_json(ROOT / "src" / "nextstep" / "data" / f"{system}.json", data)
