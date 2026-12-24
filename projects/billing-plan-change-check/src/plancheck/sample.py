"""The sample: a plan in use, the version a team wants to release, and a book of invented policies."""

CURRENT = """<billingPlan id="NINE-PAY" version="26.10">
  <downPayment percent="20"/>
  <installments count="9" firstDueAfterDays="30" remainder="last"/>
  <invoice leadDays="25" minimum="10.00" installmentFee="4.00"/>
  <adjustment increase="nextInvoice" decrease="spread" recalculate="unbilled"/>
  <nonPay tolerance="1.00" graceDays="5" noticeDays="10"/>
</billingPlan>
"""

PROPOSED = """<billingPlan id="NINE-PAY" version="26.11">
  <downPayment percent="20"/>
  <!-- the ledger team wants the odd cents up front -->
  <installments count="9" firstDueAfterDays="30" remainder="first"/>
  <!-- fewer invoices printed twice when a policy changes -->
  <invoice leadDays="15" minimum="10.00" installmentFee="4.00"/>
  <!-- complaint: a whole premium increase landed on one invoice -->
  <adjustment increase="spread" decrease="spread" recalculate="all"/>
  <!-- stop sending notices over a few dollars -->
  <nonPay tolerance="5.00" graceDays="5" noticeDays="10"/>
</billingPlan>
"""

BOOK = """account,effective,premium,pays,endorsements
DF-20114,2026-01-06,2140.00,due date,
DF-20127,2026-01-09,3365.00,invoice+12,2026-04-02 612.00
DF-20131,2026-01-12,1980.00,invoice+22,
DF-20138,2026-01-15,4210.00,due date,2026-03-20 -240.00
DF-20145,2026-01-20,2675.00,invoice+9,
DF-20152,2026-01-22,5120.00,due date,2026-05-05 1480.00
DF-20160,2026-01-27,1745.00,invoice+18,
DF-20166,2026-02-02,2990.00,stops after 3,
DF-20171,2026-02-03,3480.00,invoice+14,2026-06-11 155.00
DF-20179,2026-02-06,2265.00,due date,
DF-20183,2026-02-10,6340.00,invoice+24,
DF-20190,2026-02-12,1890.00,invoice+10 short 3.00,
DF-20196,2026-02-17,2555.00,due date,2026-07-01 -310.00
DF-20204,2026-02-19,3815.00,invoice+8,
DF-20211,2026-02-24,2430.00,invoice+16,
DF-20218,2026-02-26,4675.00,due date,2026-04-14 930.00; 2026-08-19 -205.00
DF-20225,2026-03-03,2050.00,invoice+12,
DF-20229,2026-03-04,3125.00,due date,
DF-20236,2026-03-06,1815.00,invoice+21,
DF-20242,2026-03-10,2780.00,invoice+11,2026-05-19 90.00
DF-20250,2026-03-12,5590.00,due date,
DF-20257,2026-03-17,2345.00,invoice+19,
DF-20263,2026-03-19,3260.00,stops after 5,
DF-20270,2026-03-24,1960.00,due date,2026-09-08 745.00
DF-20278,2026-03-26,2885.00,invoice+13,
DF-20284,2026-04-01,4030.00,invoice+23,
DF-20291,2026-04-02,2210.00,due date,
DF-20299,2026-04-07,3570.00,invoice+10,2026-08-05 -180.00
DF-20306,2026-04-09,1725.00,due date,
DF-20312,2026-04-14,2615.00,invoice+37,
DF-20320,2026-04-16,4445.00,invoice+15,
DF-20327,2026-04-21,2095.00,due date,2026-06-30 118.00
DF-20333,2026-04-23,3340.00,invoice+7,
DF-20341,2026-04-28,2720.00,invoice+17 short 2.50,
DF-20348,2026-04-30,1855.00,due date,
DF-20355,2026-05-05,5985.00,invoice+12,2026-07-22 1260.00
DF-20362,2026-05-07,2475.00,due date,
DF-20370,2026-05-12,3090.00,invoice+20,
DF-20376,2026-05-14,2330.00,due date,2026-10-06 -95.00
DF-20383,2026-05-19,4160.00,invoice+11,
"""
