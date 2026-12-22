"""Invented sample territory. No real company, person or price."""

QUARTER = "Q1 2027"
TARGET = 12_000_000
WEEKS_LEFT = 11
MEETING_SLOTS = 20

# deals the partner can still take on, and the industries it has delivered in
PARTNERS = {
    "lotus": {"name": "Lotusfield Automation", "kind": "Local partner", "capacity": 3,
              "industries": ["Manufacturing", "Logistics", "Retail"]},
    "harbor": {"name": "Harbor Lane Consulting", "kind": "Local partner", "capacity": 2,
               "industries": ["Insurance", "Healthcare", "Retail"]},
    "northgate": {"name": "Northgate Integration", "kind": "Global systems integrator", "capacity": 3,
                  "industries": ["Manufacturing", "Insurance", "Healthcare", "Logistics"]},
}

COMPETITORS = {
    "scripts": ("in-house scripts", "公司內部自寫程式",
                "Show who maintains the scripts today and what happens when a screen changes.",
                "請比較目前由誰維護這些程式，以及系統畫面一改版會發生什麼事。"),
    "suite": ("the workflow tool bundled with their office suite", "辦公軟體內建的流程工具",
              "Show the steps that leave the office suite: the ERP and the web portals.",
              "請聚焦在辦公軟體以外的步驟，例如 ERP 與各種網站後台。"),
    "rpa": ("another automation vendor", "另一家自動化廠商",
            "Offer a side-by-side proof on their hardest document, not their easiest.",
            "建議用貴公司最棘手的文件做實測比較，而不是最簡單的那一份。"),
}


def _a(key, name, name_zh, industry, kind, stage, value, contact, pain, pain_zh, volume, minutes, rate, rival,
       partner, delivery=None):
    return {"id": key, "name": name, "name_zh": name_zh, "industry": industry, "kind": kind, "stage": stage,
            "value": value, "contact": contact, "pain": pain, "pain_zh": pain_zh, "monthly_volume": volume,
            "minutes_each": minutes, "hourly_cost": rate, "competitor": rival, "partner": partner,
            "delivery": delivery, "slipped": False}


ACCOUNTS = [
    _a("alishan", "Alishan Precision", "阿里山精密", "Manufacturing", "Existing", "Proposal", 2_800_000, "CFO",
       "matching supplier invoices to purchase orders", "供應商發票與採購單的核對", 4200, 9, 520, "suite", "lotus",
       {"note": "Phase 1 go-live is three weeks late", "slipping": True, "recovered": False}),
    _a("jadeport", "Jadeport Logistics", "翠港物流", "Logistics", "New", "Proof", 3_200_000, "COO",
       "re-keying customs declarations from shipping documents", "依裝運文件重新輸入報關資料", 3100, 14, 480,
       "scripts", "northgate"),
    _a("banyan", "Banyan Mutual Insurance", "榕樹產物保險", "Insurance", "New", "Proof", 4_100_000, "Chief Digital Officer",
       "first review of motor claims", "車險理賠的初步審核", 2600, 22, 600, "rpa", "northgate"),
    _a("plumrain", "Plum Rain Retail", "梅雨零售", "Retail", "Existing", "Proposal", 1_900_000,
       "Head of Process Improvement", "daily price and stock updates across online shops", "各網路商店每日價格與庫存更新",
       9000, 3, 420, "scripts", "harbor", {"note": "Phase 1 live and on plan", "slipping": False, "recovered": False}),
    _a("greenridge", "Green Ridge Medical Group", "青嶺醫療體系", "Healthcare", "New", "Qualify", 3_600_000, "CIO",
       "preparing health insurance claim files", "健保申報資料的整理", 5200, 11, 550, "suite", "harbor"),
    _a("tidewater", "Tidewater Components", "潮水電子零組件", "Manufacturing", "New", "Qualify", 2_400_000, "CEO",
       "turning customer emails into sales orders", "將客戶電子郵件轉成銷售訂單", 2400, 12, 500, "rpa", "lotus"),
    _a("camphor", "Camphor Freight", "樟木貨運", "Logistics", "Existing", "Proof", 1_600_000, "CFO",
       "chasing proof of delivery before invoicing", "開立發票前追蹤簽收單", 3800, 6, 450, "suite", "lotus"),
    _a("sunmoon", "Lakeside Life", "湖畔人壽", "Insurance", "New", "Discover", 5_000_000, "COO",
       "policy change requests", "保單變更申請的處理", 4000, 15, 580, "rpa", "northgate"),
]

CLOSED_WON = 2_300_000
