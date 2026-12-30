# Day one and last day desk

New starters need an account, multi-factor sign-in and a laptop on day one. Leavers must lose access
and hand back the laptop on their last day. This app compares an HR feed with Entra ID and Intune
records for nine countries, lists each gap, and shows the PowerShell that would close it.

The people, laptops and dates are invented. Nothing is connected to a real system.

**Live demo: [day-one-last-day-desk-demo.tanglement.dev](https://day-one-last-day-desk-demo.tanglement.dev)**

## Try it

1. Read the count of gaps that need action today.
2. Open **Show the PowerShell** on a card, then press its fix button. The fix is a dry run.
3. Set **Check as of** to *in 4 days*: a leaver who was fine today now has open access.
4. Press **Show evidence (CSV)** for the list an auditor would ask for.

## How it works

- `records.py` holds the made-up HR events, accounts, laptops and laptop lead times per country.
- `core.py` holds the rules: what counts as a gap on a given date, the command for it, and the control.
- Each request starts from the same records and applies the visitor's fixes, so nothing is stored.
- Limits: one made-up company, lead times are examples, no HR or Microsoft Graph connector, and the
  commands are written for reading and have not been run against a tenant.

## Run

```
pip install -e '.[dev]'
pytest
uvicorn dayone.api:app --app-dir src --port 8080
```
