"""One invented morning at an invented cloud backup seller: fourteen messages, six tables."""

import copy

COLUMNS = {
    "messages": ["id", "agent", "play", "company", "domain", "email", "because"],
    "crm": ["id", "name", "domain", "owner", "deal_stage", "deal_activity"],
    "billing": ["id", "name", "domain", "crm_id", "status", "plan_tb", "renews", "overdue_days"],
    "product": ["id", "name", "domain", "used_tb"],
    "support": ["id", "name", "domain", "severity", "status", "opened"],
    "people": ["email", "name", "company", "status", "last_email"],
}

RULES = {
    "quiet_days": 7,
    "full_percent": 80,
    "renew_days": 90,
    "deal_days": 30,
    "claims": [
        "You can search a backup and bring back one file without restoring the whole account.",
        "A report can read the backup, so the live system is left alone.",
    ],
}

MESSAGES = """id,agent,play,company,domain,email,because
M-01,Website agent,intro,Halden Freight,haldenfreight.example,maya.brandt@haldenfreight.example,Read the restore guide twice this week
M-02,Usage agent,expand,Corvane Biologics,corvane.example,ravi.menon@corvane.example,Plan is nearly full
M-03,Usage agent,expand,Tessaly Retail,tessaly.example,joan.pike@tessaly.example,Plan is nearly full
M-04,Website agent,intro,Tessaly Retail,tessaly.example,owen.clay@tessaly.example,Looked at the pricing page
M-05,Renewal agent,renew,Ostrell Cloudworks,ostrell.example,sami.haddad@ostrell.example,Plan renews soon
M-06,Usage agent,expand,Pellworth Insurance,pellworth.example,lena.voss@pellworth.example,Plan is nearly full
M-07,Website agent,intro,Quillon Energy,quillon.example,peter.nkemelu@quillon.example,Signed up for the webinar
M-08,Content agent,intro,Mirefield Media,mirefield.example,alice.tran@mirefield.example,Downloaded the cost guide
M-09,Renewal agent,renew,Brackwater Logistics,brackwater.example,hugo.silva@brackwater.example,Plan renews soon
M-10,Usage agent,expand,Brackwater Logistics,brackwater.example,hugo.silva@brackwater.example,Plan is nearly full
M-11,Content agent,intro,Anselm Robotics,anselm.example,nora.keane@anselm.example,Downloaded the cost guide
M-12,Usage agent,expand,Vexley Payments,vexleypay.example,dina.roth@vexleypay.example,Plan is nearly full
M-13,Website agent,intro,Sunderby Clinics,sunderby.example,carl.ivers@sunderby.example,Read the restore guide
M-14,Content agent,intro,Dunmore Analytics,dunmore.example,grace.obi@dunmore.example,Signed up for the webinar
"""

CRM = """id,name,domain,owner,deal_stage,deal_activity
C-101,Halden Freight,haldenfreight.example,Ines Okafor,,
C-102,Corvane Biologics,corvane.example,Tom Reyes,,
C-103,Tessaly Retail,tessaly.example,Tom Reyes,,
C-104,Ostrell Cloudworks,ostrell.example,Ines Okafor,,
C-105,Pellworth Insurance,pellworth.example,Mara Lindqvist,Negotiation,2027-01-09
C-106,Quillon Energy,quillon.example,Ines Okafor,,
C-107,Quillon Energy Partners,quillonpartners.example,Mara Lindqvist,,
C-108,Mirefield Media,mirefield.example,Tom Reyes,,
C-109,Anselm Robotics,anselm.example,Mara Lindqvist,,
C-110,Brackwater Logistics,brackwater.example,Ines Okafor,,
C-111,Sunderby Clinics,sunderby.example,Tom Reyes,,
C-112,Vexley Payments,vexley.example,Mara Lindqvist,,
C-113,Dunmore Analytics,dunmore.example,Ines Okafor,Lost,2026-06-30
C-114,Ferrowick Steel,ferrowick.example,Tom Reyes,,
"""

BILLING = """id,name,domain,crm_id,status,plan_tb,renews,overdue_days
B-201,Halden Group Holdings,haldengroup.example,,active,120,2027-02-20,0
B-202,Corvane Biologics,corvane.example,C-102,active,50,2027-08-01,0
B-203,Tessaly Retail Ltd,tessaly.example,C-103,active,50,2027-06-15,0
B-204,Ostrell Cloudworks,ostrell.example,C-104,active,80,2027-02-26,0
B-205,Pellworth Insurance,pellworth.example,C-105,active,100,2027-09-30,0
B-206,Brackwater Logistics,brackwater.example,C-110,active,60,2027-02-11,0
B-207,Vexley Payments Ltd,vexley.example,C-112,active,20,2027-10-01,0
B-208,Ferrowick Steel,ferrowick.example,C-108,active,30,2027-05-20,0
B-209,Anselm Robotics GmbH,anselm-gmbh.example,,active,10,2027-11-30,0
"""

PRODUCT = """id,name,domain,used_tb
W-1,Corvane Biologics,corvane.example,46
W-2,Tessaly Retail,tessaly.example,41
W-3,Ostrell Cloudworks,ostrell.example,52
W-4,Pellworth Insurance,pellworth.example,88
W-5,Brackwater Logistics,brackwater.example,51
W-6,Vexley Payments,vexleypay.example,18.4
W-7,Halden Group,haldengroup.example,74
"""

SUPPORT = """id,name,domain,severity,status,opened
T-900,Corvane Bio,corvane-labs.example,P3,closed,2026-12-18
T-901,Ostrell Cloudworks,ostrell.example,P3,open,2027-01-08
T-902,Dunmore Analytics,,P4,closed,2026-11-02
"""

SUPPORT_PENDING = """id,name,domain,severity,status,opened
T-913,Tessaly Retail,tessaly.example,P4,closed,2027-01-12
T-914,Corvane Biologics,corvane.example,P1,open,2027-01-12
"""

PEOPLE = """email,name,company,status,last_email
maya.brandt@haldenfreight.example,Maya Brandt,Halden Freight,ok,2026-11-20
ravi.menon@corvane.example,Ravi Menon,Corvane Biologics,ok,2026-12-02
joan.pike@tessaly.example,Joan Pike,Tessaly Retail,ok,2026-12-15
owen.clay@tessaly.example,Owen Clay,Tessaly Retail,ok,2026-10-07
sami.haddad@ostrell.example,Sami Haddad,Ostrell Cloudworks,ok,2026-12-11
lena.voss@pellworth.example,Lena Voss,Pellworth Insurance,ok,2026-12-20
peter.nkemelu@quillon.example,Peter Nkemelu,Quillon Energy,ok,2026-11-30
alice.tran@mirefield.example,Alice Tran,Mirefield Media,ok,2026-12-08
hugo.silva@brackwater.example,Hugo Silva,Brackwater Logistics,ok,2026-12-17
nora.keane@anselm.example,Nora Keane,Anselm Robotics,unsubscribed,2026-09-14
dina.roth@vexleypay.example,Dina Roth,Vexley Payments,ok,2026-12-03
carl.ivers@sunderby.example,Carl Ivers,Sunderby Clinics,ok,2026-10-22
tess.moran@sunderby.example,Tess Moran,Sunderby Clinics,ok,2027-01-09
grace.obi@dunmore.example,Grace Obi,Dunmore Analytics,ok,2026-12-01
"""

WORKSPACE = {
    "now": "2027-01-12T08:00",
    "tables": {"messages": MESSAGES, "crm": CRM, "billing": BILLING, "product": PRODUCT, "support": SUPPORT,
               "people": PEOPLE},
    "feeds": {
        "crm": {"synced": "2027-01-12T07:30", "limit_hours": 24, "pending": ""},
        "billing": {"synced": "2027-01-12T02:00", "limit_hours": 24, "pending": ""},
        "product": {"synced": "2027-01-12T06:00", "limit_hours": 24, "pending": ""},
        "support": {"synced": "2027-01-12T00:40", "limit_hours": 1, "pending": SUPPORT_PENDING},
        "people": {"synced": "2027-01-12T07:45", "limit_hours": 24, "pending": ""},
    },
    "rules": RULES,
    "answers": [],
    "switches": {},
    "sent": [],
}


def workspace() -> dict:
    return copy.deepcopy(WORKSPACE)
