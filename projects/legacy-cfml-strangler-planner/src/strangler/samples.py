"""Synthetic enrollment-platform estate: a data dictionary and five ColdFusion modules."""

from __future__ import annotations

SCHEMA: dict[str, dict[str, str]] = {
    "plans": {"plan_id": "", "carrier_id": "", "plan_name": "", "monthly_premium": "", "state": ""},
    "agents": {"agent_id": "", "agent_name": "", "npn": "", "email": "PII"},
    "commissions": {"commission_id": "", "agent_id": "", "month": "", "amount": ""},
    "members": {"member_id": "", "first_name": "PII", "last_name": "PII", "ssn": "PHI", "dob": "PHI",
                "plan_id": "", "enrolled_at": ""},
    "member_diagnoses": {"dx_id": "", "member_id": "", "icd10_code": "PHI", "diagnosis_text": "PHI"},
    "payments": {"payment_id": "", "member_id": "", "card_number": "PCI", "card_exp": "PCI",
                 "cvv": "PCI", "amount": ""},
}

MODULES: dict[str, dict] = {
    "quote_lookup.cfm": {
        "title": "Public plan quote", "baseline_rps": 14,
        "blurb": "Anonymous visitors compare plans by state and carrier. The busiest page at Open Enrollment.",
        "source": """<cfparam name="url.zip" default="">
<cfparam name="url.carrier" default="1">
<cfquery name="plans" datasource="enroll">
  SELECT TOP 20 plan_id, plan_name, ISNULL(monthly_premium, 0) AS monthly_premium
  FROM dbo.plans WITH (NOLOCK)
  WHERE state = <cfqueryparam value="#url.zip#" cfsqltype="cf_sql_varchar">
    AND carrier_id = <cfqueryparam value="#url.carrier#" cfsqltype="cf_sql_integer">
  ORDER BY monthly_premium
</cfquery>
<cfoutput query="plans">#plans.plan_name#: #plans.monthly_premium#</cfoutput>
""",
    },
    "agent_commissions.cfm": {
        "title": "Agent commission report", "baseline_rps": 1,
        "blurb": "Agents download a month of commissions. Rarely used, but it builds its SQL from the URL.",
        "source": """<cfquery name="rows" datasource="enroll">
  SELECT a.agent_name, a.email, c.month, c.amount
  FROM agents a
  JOIN commissions c ON c.agent_id = a.agent_id
  WHERE a.agent_id = #url.agent#
    AND c.month = '#url.month#'
</cfquery>
<cfoutput query="rows">#rows.agent_name#,#rows.email#,#rows.amount#</cfoutput>
""",
    },
    "member_profile.cfc": {
        "title": "Member profile", "baseline_rps": 6,
        "blurb": "Call-center agents open a member with plan and diagnoses. It also writes the SSN to a log.",
        "source": """<cffunction name="get" access="remote" returntype="query">
  <cfargument name="member_id" type="numeric">
  <cfquery name="m" datasource="enroll">
    SELECT m.first_name, m.last_name, m.ssn, m.dob, d.icd10_code, d.diagnosis_text
    FROM members m
    LEFT JOIN member_diagnoses d ON d.member_id = m.member_id
    WHERE m.member_id = <cfqueryparam value="#arguments.member_id#" cfsqltype="cf_sql_integer">
  </cfquery>
  <cflog file="member_access" text="viewed #m.last_name# ssn=#m.ssn#">
  <cfreturn m>
</cffunction>
""",
    },
    "take_payment.cfm": {
        "title": "Take a card payment", "baseline_rps": 4,
        "blurb": "Stores the card number and CVV in our own database, and builds the amount into the SQL.",
        "source": """<cfquery name="pay" datasource="enroll">
  INSERT INTO payments (member_id, card_number, card_exp, cvv, amount)
  VALUES (<cfqueryparam value="#form.member_id#" cfsqltype="cf_sql_integer">,
          <cfqueryparam value="#form.card_number#" cfsqltype="cf_sql_varchar">,
          <cfqueryparam value="#form.card_exp#" cfsqltype="cf_sql_varchar">,
          <cfqueryparam value="#form.cvv#" cfsqltype="cf_sql_varchar">,
          #form.amount#)
</cfquery>
<cfquery name="newid" datasource="enroll">SELECT @@IDENTITY AS payment_id</cfquery>
<cfoutput>Payment #newid.payment_id# accepted</cfoutput>
""",
    },
    "enroll_member.cfm": {
        "title": "Enroll a member", "baseline_rps": 5,
        "blurb": "Calls a stored procedure that holds the enrollment rules, with SSN and date of birth.",
        "source": """<cfstoredproc procedure="dbo.sp_EnrollMember" datasource="enroll">
  <cfprocparam value="#form.ssn#" cfsqltype="cf_sql_varchar">
  <cfprocparam value="#form.dob#" cfsqltype="cf_sql_date">
  <cfprocparam value="#form.plan_id#" cfsqltype="cf_sql_integer">
  <cfprocresult name="r">
</cfstoredproc>
<cfquery name="stamp" datasource="enroll">
  UPDATE members SET enrolled_at = GETDATE()
  WHERE member_id = <cfqueryparam value="#r.member_id#" cfsqltype="cf_sql_integer">
</cfquery>
""",
    },
}
