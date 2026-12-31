"""The made-up statement of work, the four client mails and the made-up rate card."""
from datetime import date

TITLE = "Statement of Work: Sales Dashboard"
PARTIES = "Between Ferrow Home Supply (the Client) and your firm (the Consultancy). Made up."
GO_LIVE = date(2027, 3, 12)
RATE = 165
EXTRA_HOURS_PER_DAY = 4

# number, hours, removable, name
DELIVERABLES = [
    ("2.1", 40, False, "Data model"),
    ("2.2", 32, False, "Overview page"),
    ("2.3", 24, True, "Product page"),
    ("2.4", 24, True, "Store comparison page"),
    ("2.5", 12, False, "Filters"),
    ("2.6", 8, True, "Spreadsheet export"),
    ("2.7", 16, True, "Monday summary email"),
    ("2.8", 8, True, "Two training sessions"),
    ("2.9", 8, False, "Nightly refresh"),
]
FEE = RATE * sum(d[1] for d in DELIVERABLES)

PAGES = [
    [
        ("1", "Purpose", [
            "The Consultancy will build a sales dashboard that shows the Client's managers how stores and products are selling.",
        ]),
        ("2.1", "Data model", ["A data model in the Client's data warehouse built from the data sources named in section 3."]),
        ("2.2", "Overview page", ["An overview page showing sales, units and margin by month and by store."]),
        ("2.3", "Product page", ["A product page showing sales and margin by product category, with a list of the twenty best sellers."]),
        ("2.4", "Store comparison page", ["A store page comparing each store with the same month of the year before."]),
        ("2.5", "Filters", ["Filters for date, region and store on every page of the dashboard."]),
        ("2.6", "Spreadsheet export", ["A button that downloads any table on the dashboard as a spreadsheet file."]),
        ("2.7", "Monday summary email", ["A summary of the past week's sales, sent by email to store managers every Monday."]),
        ("2.8", "Two training sessions", ["Two training sessions of ninety minutes each for the Client's managers."]),
        ("2.9", "Nightly refresh", ["The dashboard data is refreshed once every night."]),
    ],
    [
        ("3", "Data sources", [
            "The dashboard uses only three data sources: the sales order table, the product table and the store table "
            "in the Client's data warehouse.",
            "Adding any other data source is a change to this Statement of Work.",
        ]),
        ("4", "Not included", [
            "Forecasts and predictions of future sales are not included.",
            "Alerts or messages triggered by the data, other than the Monday summary email, are not included.",
            "A separate mobile app and writing data back into the Client's systems are not included.",
        ]),
        ("5", "Fee and dates", [
            f"The fixed fee is ${FEE:,}.",
            "Go-live, the day managers start using the dashboard, is Friday, March 12, 2027.",
        ]),
        ("6", "Changes", [
            "Work not listed in section 2 is done only after both parties sign a change order stating the hours, "
            "the price and the new go-live date.",
        ]),
    ],
]

MAILS = [
    {
        "id": "export", "label": "Download the product page", "first": "Dana", "who": "Dana, finance lead",
        "text": "Hi, on the product page of the dashboard, can our managers download the best-seller list as a spreadsheet? Thanks",
        "hours": 0,
    },
    {
        "id": "forecast", "label": "Add a sales forecast", "first": "Luis", "who": "Luis, sales director",
        "text": "Hi, the leadership team loved the preview. Could you also build a forecast of next quarter's sales into the "
                "dashboard? Would be great to have it when we launch.",
        "hours": 32,
    },
    {
        "id": "alerts", "label": "Region filter and a text alert", "first": "Priya", "who": "Priya, operations manager",
        "text": "Hi, two things for the store page: we need to filter it by region, and can it text a store manager when "
                "daily sales drop sharply?",
        "hours": 18,
    },
    {
        "id": "stars", "label": "One more column: star rating", "first": "Sam", "who": "Sam, merchandising",
        "text": "Tiny one! Next to each product, can you show the star rating shoppers give it on our website? "
                "It's just one column.",
        "hours": 14,
    },
]
