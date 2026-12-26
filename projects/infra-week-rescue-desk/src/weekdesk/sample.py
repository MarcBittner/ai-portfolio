"""An invented team of six and its week. The same three tables a visitor can paste for a team of their own."""
from functools import lru_cache

from .tables import read_week

JOBS = """id,job,system,hours,skill,where,due,date set by,after,not with
VPN,VPN gateway: patch the exploited flaw,network,2,network,window,Thu,directive,,
SW-A,Core switch firmware: first half,network,2,network,window,Thu,audit,,SW-B
SW-B,Core switch firmware: second half,network,2,network,window,Sat,audit,,SW-A
FW,Firewall rule review for the assessors,network,3,network,desk,Fri,audit,,
RT,Restore test: finance database,finance,3,backup,desk,Wed,own,,
RT-OK,Finance signs off the restored copy,finance,1,analyst,desk,Thu,own,RT,
DB,Finance database server: security patch,finance,3,database,window,Fri,directive,RT-OK,
HV-A,Hypervisor hosts: patch first half,virtual,3,virtualization,window,Sat,audit,,HV-B
HV-B,Hypervisor hosts: patch second half,virtual,3,virtualization,window,Sat,audit,,HV-A
DC,Domain controllers: monthly patch,identity,2,identity,window,Sat,audit,,
PRIV,Privileged account review,identity,4,identity,desk,Fri,audit,,
KEYS,Cloud admin keys: rotate,cloud,2,identity,desk,Tue,audit,,
TEL,Phone system certificates,telecom,2,telecom,desk,Wed,own,,
BKUP,Backup report for the assessors,backup,2,backup,desk,Fri,audit,,
FILE,File servers: monthly patch,files,2,server,window,Sat,own,,
IMG,Laptop image: new build,endpoint,4,server,desk,Fri,own,,
ASSET,Asset list for the assessors,inventory,4,analyst,desk,Fri,audit,,
RUN,Recovery runbook: update,recovery,3,analyst,desk,Fri,own,,
MIG-1,Storage migration: step 1,storage,4,server,desk,later,,,
MIG-2,Storage migration: step 2,storage,4,server,desk,later,,MIG-1,
"""

PEOPLE = """name,cleared for,learning,Mon,Tue,Wed,Thu,Fri,windows
Priya,network,,5,5,5,5,5,2
Omar,server; backup,network,5,5,5,0,5,2
Luis,database; backup,,5,5,5,0,5,2
Mei,virtualization; server,database,5,0,5,0,5,2
Dana,identity; server,,5,5,0,5,0,2
Tom,analyst; telecom,,5,5,5,5,5,1
"""

WINDOWS = """day,hours,systems
Tue,4,finance; virtual
Wed,4,network; telecom
Sat,6,any
"""

EVENTS = [
    {"id": "sick", "label": "Priya is out until Wednesday", "events": [{"type": "away", "person": "Priya", "until": "Wed"}]},
    {"id": "restore", "label": "The finance restore test failed on Monday", "events": [{"type": "failed", "job": "RT", "hours": 3}]},
    {"id": "exploited", "label": "The hypervisor flaw is now exploited: due Friday",
     "events": [{"type": "pulled", "job": "HV-A", "due": "Fri"}, {"type": "pulled", "job": "HV-B", "due": "Fri"}]},
]


@lru_cache(1)
def sample():
    return read_week(JOBS, PEOPLE, WINDOWS)
