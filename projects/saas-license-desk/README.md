# saas-license-desk

A one-person IT desk for a company that is adding people faster than it is adding process. It holds a register of 12 SaaS apps, their owners, tiers, prices and seats, and checks every seat against the HR roster. It finds leavers who still hold access (a CRM admin seat, an ex-designer's Google account), seats nobody has used in 60 days, apps with more seats assigned than bought, apps nobody owns, and apps without MFA. People on approved leave are left alone. Each reclaimable seat can be removed in one click and the saving is counted.

The same desk turns an IT request into a category, a priority and a step-by-step SOP (lost laptop, onboarding, offboarding, access request, license true-up), shows the standard app stack and monthly cost for a new hire, and forecasts what the next N hires will cost, including the price-tier steps and the seats you will have to buy.

The company is fictional (18 people, 12 apps) and bundled in the app. Nothing real is read or changed; state resets on request. No model is called: every finding is a rule you can read in `core.py`, and a request no rule matches is labelled as unmatched.

**Live:** https://saas-license-desk-demo.tanglement.ai

## Try this (about three minutes)

1. Press **Run reconcile**. The first rows are leavers: ex-employees whose Google Workspace, Salesforce admin and other seats are still active.
2. Press **Reclaim** on one. The demo state is shared by all visitors: use **Reset demo data** to start over. Seats and monthly spend drop, and "Reclaimed this session" counts the saving.
3. Scroll the findings: Zoom has more seats assigned than purchased, and Zoom and Teams overlap.
4. Run **Forecast** for 25 hires: which apps change tier and which run past their purchased seats.
5. Triage "my laptop was stolen": priority P1 and the SOP appears. Try a request no rule matches and see it labelled as unmatched.

## Technical details

- FastAPI, one static page, no database; state is in process. `./run.sh setup|serve|test|lint`.
- `src/saas_desk/data.py` is the synthetic roster and seat exports; `core.py` holds the reconcile rules, forecast and SOPs; `api.py` the routes.
- Dormant threshold 60 days, leave grace 90 days. Tier steps are illustrative.
- Tests: `tests/test_core.py`.
