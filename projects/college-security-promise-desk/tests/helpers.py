"""Small books that can be worked out by hand. Everyone has 4 hours a day. The week starts Monday 5 October 2026."""
from promise.tables import parse_book

PEOPLE = "name,role,skills,knows,week 1,week 2,week 3,week 4,rate"
COLLEGES = "college,contact,covers,hours left,rate,notice days,handover hours,access days"
WORK = "id,college,work,needs,hours,due,set by,can move to,risk,owner,not by,not before"


def person(name="Ana", skills="policy", knows="North", hours=20, rate=""):
    return f"{name},analyst,{skills},{knows},{hours},{hours},{hours},{hours},{rate}"


def college(name="North", covers="policy", left=500, notice=0, handover=0, access=0):
    return f"{name},Registrar,{covers},{left},100,{notice},{handover},{access}"


def work(id, hours, due="2026-10-09", set_by="contract", to="", risk="low", owner="Ana", needs="policy",
         college="North", not_by="", start=""):
    return f"{id},{college},Work {id},{needs},{hours},{due},{set_by},{to},{risk},{owner},{not_by},{start}"


def book(people, colleges, items):
    return parse_book("2026-10-05", "\n".join([PEOPLE, *people]), "\n".join([COLLEGES, *colleges]),
                      "\n".join([WORK, *items]))
