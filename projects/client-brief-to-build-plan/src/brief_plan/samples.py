BRIEF = """We run a plumbing and HVAC company with 12 technicians. Customers should be able to book a service visit online and cancel it up to a day before.
Dispatchers must assign each job to a technician and see all jobs for the week.
Technicians need to upload photos and notes from the job site on their phones.
The system should be fast and easy to use, and notify customers when the technician is on the way.
We want a monthly report of jobs, revenue, etc.
Managers should approve any discount over 10%.
It has to be secure because we store customer addresses and payment references."""

CODE = '''import requests, sqlite3

API_KEY = "sk_live_51Hxyz90abcdef"

def load_orders(db, customer_ids, seen=[]):
    out = []
    for cid in customer_ids:
        cur = db.cursor()
        cur.execute(f"SELECT * FROM orders WHERE customer_id = {cid}")
        rows = cur.fetchall()
        for r in rows:
            seen.append(r)
            out.append(r)
    return out

def push_to_erp(order):
    try:
        resp = requests.post("https://erp.example.com/orders", json=order)
        print("sent", resp.status_code)
    except:
        pass
'''
