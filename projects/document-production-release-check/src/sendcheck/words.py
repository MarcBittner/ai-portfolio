"""Sentence parts for the made-up documents. Slots in braces are filled by gen.py."""

SLOTS = {
    "product": ["CV-40 valve", "CV-40", "CV-40", "the forty", "blue body valve", "the valve", "the part"],
    "who": ["Dana", "Luis", "Kerry", "Noor", "Sam", "Robin", "Owen", "Alex", "Jamie", "Devi", "Marta", "Chris"],
    "day": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "the 3rd", "the 9th", "the 17th", "month end"],
    "month": ["January", "February", "March", "April", "May", "June", "August", "October", "November"],
    "n": ["12", "40", "60", "85", "120", "200", "300", "450", "600", "900"],
    "lot": ["L-2041", "L-2107", "L-2216", "L-2290", "L-2355", "L-2418", "L-2502", "L-2577", "L-2630"],
    "pct": ["3", "5", "8", "11", "14", "20"],
    "room": ["room 2", "the small room", "the canteen", "bay 4", "the front office", "the lab"],
    "other": ["CV-25", "CV-12", "gate valve", "check valve", "strainer"],
    "client": ["the water utility", "the dairy account", "the brewery account", "the hotel group", "the distributor"],
}

OPENERS = [
    "{who}, quick one.", "Hi {who},", "{who}, following up from {day}.", "Morning.", "As discussed on {day}.",
    "{who}, see below.", "Short update.", "For your file.", "Not urgent, but read before {day}.", "One more thing.",
]
CLOSERS = [
    "Thanks.", "Call me if unclear.", "I will check again {day}.", "Let me know by {day}.", "Regards, {who}.",
    "More after the shift meeting.", "Please keep {who} posted.", "No reply needed.", "Talk {day}.", "Cheers, {who}.",
]
FILLER = [
    "I spoke with {who} about it in {room}.", "The sheet is in the usual folder.", "Numbers may move by {day}.",
    "{who} has the details.", "We went over this in {room} on {day}.", "I have not checked the second page yet.",
    "Same as the note from {month}.", "Please do not wait for me.", "I can take this on if {who} is out.",
    "There were {n} lines on the list.", "Nothing else changed since {day}.", "Let us not lose another week.",
]

RELEVANT = {
    "late": [
        "The truck to the buyer left {n} units short again.", "Delivery of {product} slips to {day}.",
        "We are {n} pieces behind the schedule the buyer gave us for {month}.", "Their dock turned the truck away.",
        "I cannot promise {day} for the next shipment.", "The shortfall for {month} is now {pct} percent.",
        "Tell them it ships late, but do not give a new date yet.", "They are counting every missed pallet.",
        "We split the load and the rest follows {day}.", "Backlog on {product} is {n} and growing.",
    ],
    "leak": [
        "{n} units from lot {lot} leaked at the seat.", "Pressure test on {product} failed at {pct} bar.",
        "The blue ones are weeping at the joint again.", "Porous casting found in lot {lot}.",
        "We reworked {n} pieces before they went out.", "Field return from the buyer shows the same crack.",
        "Seat material was changed in {month} and the failures started after.", "Hold lot {lot} until it is retested.",
        "Two more came back wet.", "The drawing change did not fix the seat.",
    ],
    "price": [
        "The buyer refuses the new price for {product}.", "They want a credit of {pct} percent for the late lots.",
        "Clause 9 of the supply agreement sets the cure period.", "Their invoice deducts cover purchases.",
        "They bought {n} units elsewhere and want us to pay the difference.",
        "Penalty under the agreement starts after thirty days.", "The forecast they changed in {month} was never signed.",
        "Finance booked a reserve for the claim.", "Their letter counts the delay from {month}.",
    ],
    "capacity": [
        "Line two cannot make more than {n} a week of {product}.", "We moved the forty behind the {other} order.",
        "Overtime on {day} is the only way to catch up.", "The second spindle is down until {day}.",
        "I put {client} ahead of them this week, do not spread that.", "Scrap on {product} ran {pct} percent.",
        "We accepted more forecast than the plant can build.", "Castings are the bottleneck for the big account.",
    ],
    "resin": [
        "The resin supplier pushed the lot to {day}.", "Without resin we stop {product} on {day}.",
        "We had a second source and did not place the order.", "Seal compound is on allocation until {month}.",
        "Castings arrived {n} short.", "The foundry says porosity is within their sheet.",
    ],
}

# Same words as the relevant ones, about things that are not in the dispute.
NEAR = {
    "other_late": [
        "The truck to {client} left {n} units short.", "Delivery of the {other} slips to {day}.",
        "We are {n} pieces behind for {client} in {month}.", "I cannot promise {day} for the {other} shipment.",
        "Backlog on the {other} is {n}.", "They want a credit of {pct} percent.", "Hold lot {lot} until it is retested.",
        "Pressure test on the {other} failed at {pct} bar.",
    ],
    "tradeshow": [
        "The {product} will be on the middle table at the trade show.", "Booth crates leave {day}.",
        "We need {n} brochures for the CV-40.", "The buyer may walk past, so have {who} on the stand.",
        "Hotel for the show is booked until {day}.", "The banner spells the CV-40 name wrong.",
    ],
    "marketing": [
        "Photo shoot of the CV-40 is {day} in {room}.", "Please polish {n} sample valves for the pictures.",
        "The catalogue page for {product} goes to print {day}.", "New web copy calls the forty our best seller.",
        "The newsletter features the blue body valve this {month}.", "{client} asked for a CV-40 sample.",
    ],
    "training": [
        "CV-40 assembly training for new starters is {day}.", "Bring safety glasses to {room}.",
        "{who} will show how to seat the CV-40 gasket.", "Sign the sheet, {n} places only.",
        "The leak test bench demo moved to {day}.", "Late arrivals cannot join the course.",
    ],
    "plant": [
        "Forklift check due on {day}.", "Compressor service is late again.", "Returns bin in {room} is full.",
        "Count stock of {other} on {day}.", "The roof leak over {room} is back.", "Supply agreement for coffee renews in {month}.", "Resin floor coating in bay 4 starts {day}.",
    ],
}

PLAIN = {
    "lunch": ["Lunch on {day} is pizza.", "Who wants the noodle place?", "I owe {who} a coffee.",
              "The fridge gets cleared on {day}.", "Order by ten.", "Vegetarian option this time."],
    "hr": ["Timesheets are due {day}.", "Open enrolment closes in {month}.", "Welcome our new starter on {day}.",
           "Holiday requests go to {who}.", "The handbook has a new page.", "Reviews begin next {month}."],
    "it": ["Password reset required before {day}.", "The printer in {room} is offline.", "Mail will be down {day} night.",
           "Do not open the invoice attachment from unknown senders.", "New laptops arrive {month}.",
           "Ticket {n} is closed."],
    "travel": ["Flight lands {day} at noon.", "Keep the taxi receipts.", "Expense report {n} was approved.",
               "Rental car is under {who}.", "The per diem changed in {month}.", "Book the early train."],
    "social": ["Happy birthday {who}.", "Raffle tickets are on sale in {room}.", "Fire drill {day} at ten.",
               "Car park closes {day} for painting.", "Football pool results attached.", "Cake in {room}."],
}

# Talk that names nothing: used in relevant and in ordinary documents alike.
OBLIQUE = [
    "Same problem as last week.", "They are not happy about it.", "Can you hold that one back for now?",
    "I would rather say this on the phone.", "It happened again on the night shift.", "{who} wants a number by {day}.",
    "Do not put this on the board yet.", "The account is asking questions.", "We may have to redo {n} of them.",
    "That date is not going to hold.", "Ask {who} what was promised.", "The second lot looks like the first.",
    "This will cost us.", "Keep it between the two of us until {day}.", "We knew this was coming in {month}.",
]

# A passing mention that brings a document into the search, whatever the document is about.
MENTIONS = [
    "This is on the forty.", "Same for the blue ones.", "Copy in the buyer file.", "Filed under CV-40.",
    "The buyer desk has it.", "It sits with the CV-40 papers.", "Label it blue body.", "{who} handles the forty.",
]

ADVICE = [
    "My advice is to answer the {month} claim only in writing and through me.",
    "I do not think the buyer can rely on clause {n} without proving notice.",
    "Please treat this as legal advice and keep it inside the company.",
    "Our exposure on lot {lot} depends on what was said on {day}.",
    "I recommend that we preserve all records from {month} onward.",
    "Do not concede fault on the {product} until we have the test data.",
    "The agreement lets us cure within thirty days if notice goes out by {day}.",
    "I would not offer a credit of {pct} percent without a release.",
    "If they raise the {n} missing units, refer them to me.",
    "We should assume every message about lot {lot} may be read later.",
    "Your draft admits too much; delete the second paragraph before {day}.",
    "Work product: my notes of the call with {who} for the expected dispute.",
]
ADVICE_SUBJECTS = ["claim strategy", "your draft reply", "notice under the agreement", "record keeping", "lot {lot}"]
SUBJECTS = [
    "{product} {month}", "Re: {day}", "lot {lot}", "Fwd: schedule", "quick question", "Re: Re: numbers", "update",
    "{who} asked", "for {day}", "notes", "see attached", "Re: {client}",
]
ATTACHMENT_NAMES = ["schedule_{month}.xlsx", "lot_{lot}.pdf", "notes_{day}.docx", "sheet_{n}.xlsx", "report_{n}.pdf"]
