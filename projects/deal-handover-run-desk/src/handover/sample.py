from .model import Doc

DOCS = [
    Doc(id="order", name="Signed order form", text="""ORDER FORM, signed 14 January 2027
Customer: Larkfield Foods
Plan: Business
Seats: 120
Term: 24 months
Annual value: $57,600
Start date: 1 February 2027
Included: single sign-on, standard support, two admin training sessions"""),
    Doc(id="call", name="Sales call notes, 12 January", text="""Joined: Dana Reyes (IT lead), Sam Okoro (operations).
Main contact: Dana Reyes, dana.reyes@larkfield.example, +1 555 010 7788
They want to go live on 22 February 2027, before the spring audit.
Dana asked about the old file server. I told them we will import their old folders before go-live.
Single sign-on is a must. We will set up single sign-on in week one."""),
    Doc(id="mail", name="Email from the customer, 20 January", text="""Hi, quick heads-up. We hired faster than planned, so please set us up for 150 seats.
Sam runs the warehouse side and will join the training.
Thanks, Dana"""),
]
