"""Three invented workflows from closed projects. Hours and rebuild counts are part of the sample."""

STORES = """# Store turnaround screen
Built for Quillmark Pets, Project Lantern.

## Goal
Rank the stores to fix, move or close, and write one page for the steering group.

## Tell the model
The client is a family-owned pet retailer in the Pacific Northwest with about 140 stores.
It is the only chain in its area with its own distribution center.
Revenue is $412.6 million, up from $381m last year.
Use the file quillmarkpets_stores.xlsx: store, sales, rent, payroll, margin.

## Steps
1. Mark a store as weak when its margin is below 18.2%.
2. Compare its rent with $214k a year, the average.
3. Say why customers leave. Known reason: shoppers switch to the big box chain once it opens within three miles.
4. For each weak store choose fix, move or close, with one reason from the file.
5. Check that at least 90% of stores have a choice before you write the page.
6. Address the page to Odile Marrant.
"""

STORES_SHEET = """client: Quillmark Pets
alias: QMP
code: Project Lantern
person: Odile Marrant
fact: revenue = $412.6m
fact: revenue last year = $381.3m
fact: EBITDA = $75.1m
fact: average rent = $214,000
fact: stores = 143
source: shoppers switch to the big box chain once it opens within three miles, mostly for food and litter
terms: ask
"""

PRICES = """# Price change tracker

## Goal
Each week, list the items whose price moved more than {{threshold}} and draft a note to the sales team.

## Tell the model
You help a distributor watch supplier prices.
Use the file norvane-supply-prices.csv: item, supplier, old price, new price.

## Steps
1. Work out the change for each item. Leave out items without an old price.
2. Group the items by supplier.
3. Freight is 11.4% of sales. Add it to the new cost before you compare margins.
4. Draft the note in at most 120 words. Name no supplier outside the table.

## Inputs
- {{threshold}}: price change worth a note, for example 3%
- {{currency}}: the currency of the file
"""

PRICES_SHEET = """client: Norvane Supply
code: Project Harrow
fact: sales = $96.4m
fact: freight cost = $11.0m
fact: warehouses = 38
terms: free
"""

INTERVIEWS = """# Member interview summary
Built for a credit union in the Southeast.

## Goal
Turn interview notes into themes, each with two quotes.

## Steps
1. Read the notes in castellan_interviews.docx.
2. Group the answers into at most six themes.
3. Give each theme two quotes without names.
"""

INTERVIEWS_SHEET = """client: Castellan Credit Union
code: Project Heron
fact: members = 214,000
terms: never
"""

WORKFLOWS = [
    {"id": "stores", "title": "Store turnaround screen", "rebuilt": 5, "hours": 24,
     "text": STORES, "sheet": STORES_SHEET,
     "next": {"client_name": "Zennor Pet Supply", "project_name": "Project Slate", "contact_name": "the store director",
              "revenue": "$238m", "revenue_last_year": "$251m", "average_rent": "$165,000",
              "ebitda_to_revenue": "9.5%", "own_research": "online rivals deliver the next day"}},
    {"id": "interviews", "title": "Member interview summary", "rebuilt": 7, "hours": 10, "text": INTERVIEWS,
     "sheet": INTERVIEWS_SHEET, "next": {"client_name": "a regional bank"}},
    {"id": "prices", "title": "Price change tracker", "rebuilt": 3, "hours": 16, "text": PRICES, "sheet": PRICES_SHEET,
     "next": {"client_name": "Pellam Fasteners", "threshold": "4%", "currency": "US dollars",
              "freight_cost_to_sales": "7.9%"}},
]
