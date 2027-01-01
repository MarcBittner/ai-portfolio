"""Two weeks of each leader's work. Every name and row is made up."""

# Working days of the two weeks before the session, as days since the first one. The session is day 14.
DAYS = [(0, "Week 1 Thu"), (1, "Week 1 Fri"), (4, "Week 2 Mon"), (5, "Week 2 Tue"), (6, "Week 2 Wed"),
        (7, "Week 2 Thu"), (8, "Week 2 Fri"), (11, "Week 3 Mon"), (12, "Week 3 Tue"), (13, "Week 3 Wed")]
NOW = 14 * 24 + 9

# One line per change: author, approver, hour opened, clock hours until approved, service, title.
# A "-" means nobody has approved it yet. Four lines to a working day.
NADIA = """
Ravi Nadia 10 30 billing Round invoice totals once, not per line
Jo Nadia 11 27 checkout Keep the cart when the session renews
Mika Nadia 14 20 notifications Retry failed receipt emails
Chen Ravi 15 2 admin Fix a typo on the refunds screen
Ravi Nadia 9 58 billing Charge a plan change on the day it happens
Jo Nadia 11 54 checkout Show tax before the last step
Mika Nadia 13 68 notifications Stop sending receipts for free orders
Chen Nadia 16 49 admin Add a search box to the order list
Ravi Nadia 10 31 billing Move invoice numbers to one counter
Jo Jo 11 1 checkout Update the button label
Mika Nadia 14 22 notifications Queue password emails first
Chen Nadia 17 19 admin Export orders as a file
Ravi Nadia 9 34 billing Retry a declined card the next morning
Jo Nadia 10 26 checkout Remember the delivery address
Mika Nadia 13 29 notifications Add the order number to the subject line
Chen Nadia 15 44 admin Hide test accounts from reports
Ravi Nadia 10 35 billing Credit unused days on cancellation
Jo Nadia 12 21 checkout Accept spaces in card numbers
Mika Ravi 14 3 notifications Correct a broken link in the footer
Chen Nadia 16 18 admin Sort refunds by date
Ravi Nadia 9 33 billing Log every failed charge
Jo Nadia 11 31 checkout Warn before a duplicate order
Mika Nadia 13 53 notifications Let customers pick email or text
Chen Nadia 15 27 admin Show who edited an order
Ravi Nadia 10 73 billing Split tax by country on invoices
Jo Nadia 11 70 checkout Keep the discount after going back
Mika Nadia 14 67 notifications Batch the nightly summary
Chen Ravi 16 2 admin Rename a column
Ravi Nadia 9 28 billing Stop double charging on a slow network
Jo Nadia 10 23 checkout Load the payment form sooner
Mika Nadia 13 30 notifications Send a receipt in the customer's language
Chen Nadia 15 20 admin Require a reason for a manual refund
Ravi Nadia 10 26 billing Close the month's invoices automatically
Jo Nadia 11 27 checkout Show a clear message when a card is refused
Mika Nadia 14 19 notifications Remove an unused email template
Chen Nadia 16 17 admin Page through long order lists
Ravi Nadia 9 - billing Send invoices to a second address
Jo Nadia 10 11 checkout Save the cart for a week
Mika Nadia 11 9 notifications Stop retrying a bad address
Chen Nadia 12 - admin Add a filter for unpaid orders
"""

TOM = """
Ana Omar 10 20 payments Retry a payout that timed out
Ben Lena 11 5 data Add the refund column to the daily table
Cruz Lena 14 22 tools Cache the build step
Dee Priya 15 3 payments Fix a rounding note on statements
Eli Lena 9 26 data Backfill last month's orders
Fay Lena 11 4 tools Pin the test runner version
Ana Priya 13 18 payments Log the bank's reply code
Gus Omar 16 21 data Drop an unused report
Ben Lena 10 27 data Move the nightly job earlier
Cruz Lena 11 2 tools Clean up old preview sites
Dee Priya 14 19 payments Block a duplicate payout
Hal Omar 17 17 data Alert when a load is empty
Eli Lena 9 30 data Split the customer table
Fay Lena 10 6 tools Shorten the deploy log
Ana Omar 13 23 payments Add a payout status page
Gus Omar 15 24 data Mask emails in the reporting copy
Ben Lena 10 28 data Retry a failed export
Cruz Lena 12 3 tools Update the code formatter
Dee Priya 14 20 payments Store the reason for a held payout
Hal Omar 16 25 data Rename the revenue view
Eli Omar 9 22 data Speed up the finance query
Fay Lena 11 27 tools Make the release script safe to rerun
Ana Priya 13 4 payments Correct the holiday calendar
Gus Omar 15 19 data Add a test for currency rates
Ben Lena 10 30 data Archive raw files after a month
Cruz Lena 11 21 tools Give every service a health page
Dee Priya 14 2 payments Fix the wording on a bank error
Hal Omar 16 18 data Keep one copy of each event
Eli Lena 9 29 data Load partner files on arrival
Fay Lena 10 26 tools Rotate the build keys
Ana Omar 13 22 payments Pause payouts to a flagged account
Gus Omar 15 23 data Show when a dashboard was last filled
Ben Lena 10 20 data Handle a late partner file
Cruz Lena 11 - tools Move builds to the new machines
Dee Priya 14 3 payments Add a missing index
Hal Omar 16 - data Rebuild the monthly totals
Eli Lena 9 - data Change how refunds are counted
Fay Lena 10 - tools Replace the deploy approval step
Gus Omar 11 - data Send finance a month-end file
Ben Lena 12 - data Remove the old load job
"""

# The fifth column is the team that asked for the change.
INES = """
Noor Ines 10 20 product Preview sites for the new signup page
Pat Noor 11 4 platform Upgrade the cluster
Quin Noor 14 26 payments A separate database for the payout service
Rosa Pat 15 30 data More room for the nightly load
Sid Noor 9 2 platform Rotate certificates
Noor Ines 11 52 product Turn on a feature for one country
Pat Noor 13 28 payments Audit log for payout changes
Quin Pat 16 75 data Read-only access for an analyst
Rosa Noor 10 3 platform Trim log storage
Sid Noor 11 49 product A test environment that matches live
Noor Ines 14 31 data Schedule a job without a ticket
Pat Noor 17 5 platform Patch the build machines
Quin Noor 9 80 payments Secret storage for the bank key
Rosa Pat 10 24 product Rollback button for the web app
Sid Noor 13 4 platform Clean up unused disks
Noor Ines 15 27 product Send app errors to the team that owns them
Pat Noor 10 29 data Copy of live data with names removed
Quin Pat 12 3 platform Renew the domain names
Rosa Noor 14 76 payments Alert when payouts stop
Sid Noor 16 22 product Faster builds for the mobile app
Noor Ines 9 6 platform Move secrets out of config files
Pat Noor 11 51 product A queue for the email sender
Quin Noor 13 25 data A bigger worker for the month-end job
Rosa Pat 15 2 platform Tidy the network rules
Sid Noor 10 74 payments Limit who can deploy payouts
Noor Ines 11 19 data Warn before storage runs out
Pat Noor 14 3 platform Update the monitoring agent
Quin Noor 16 33 product A new service from a template
Rosa Pat 9 55 payments Restore test for the payout database
Sid Noor 10 23 product Traffic limits on the public address
Noor Ines 13 5 platform Replace an old load balancer
Pat Noor 15 30 data Keep job history for a year
Quin Noor 10 21 product Feature flags for the help center
Rosa Pat 11 4 platform Remove an unused account
Sid Noor 14 - payments A second region for payouts
Noor Ines 16 - data Let the data team make their own buckets
Pat Noor 9 - product Preview sites for the checkout page
Quin Noor 10 3 platform Fix a noisy alert
Rosa Pat 11 - payments Card data kept in a separate network
Sid Noor 12 - product One sign-on for internal tools
"""


def _changes(text, fifth):
    rows = []
    for i, line in enumerate(text.strip().splitlines()):
        author, approver, hour, wait, extra, title = line.split(" ", 5)
        day = DAYS[i // 4][1]
        hours = None if wait == "-" else int(wait)
        rows.append({
            "id": f"c{i + 1}", "day": day, "at": f"{int(hour):02d}:00", "author": author, "title": title,
            fifth: extra, "approver": approver if hours is not None else None, "asked": approver,
            "wait": hours,
        })
    return rows


def _calendar(rows):
    return [{"id": f"m{i + 1}", "day": DAYS[d][1], "what": what, "who": who, "hours": hours}
            for i, (d, what, who, hours) in enumerate(rows)]


def _told(rows):
    return [{"id": f"t{i + 1}", "day": DAYS[d][1], "from": sender, "to": to, "what": what}
            for i, (d, sender, to, what) in enumerate(rows)]


RECORDS = {
    "nadia": {
        "changes": _changes(NADIA, "service"),
        "calendar": _calendar([
            (0, "Planning and two reviews", "Product", 5), (0, "One-to-one", "Ravi", 1),
            (1, "Hiring interviews", "Recruiting", 4), (2, "Leadership meeting", "VP of engineering", 2),
            (2, "Planning", "Team", 3), (3, "Incident review, billing", "VP of engineering", 2),
            (3, "One-to-ones", "Jo, Mika", 2), (4, "Roadmap", "Product", 4), (5, "Hiring interviews", "Recruiting", 3),
            (6, "Demo and retro", "Team", 3), (7, "Leadership meeting", "VP of engineering", 2),
            (8, "One-to-one", "Chen", 1), (8, "Budget", "Finance", 3), (9, "Roadmap", "Product", 4),
        ]),
        "told": _told([
            (0, "Nadia", "Ravi", "Billing is yours now."),
            (1, "Nadia", "Team", "Tag me on anything going to production."),
            (3, "VP of engineering", "Nadia", "Any billing outage, I want to hear it from you."),
            (4, "Nadia", "Team", "We need to ship faster this quarter."),
            (8, "Ravi", "Nadia", "Two of my changes are waiting, can I merge them?"),
            (8, "Nadia", "Ravi", "Hold on, I'll look tonight."),
        ]),
    },
    "tom": {
        "changes": _changes(TOM, "team"),
        "calendar": _calendar([
            (0, "One-to-one", "Omar", 1), (0, "One-to-one", "Lena", 1), (1, "Reorganization briefing", "His manager", 1),
            (2, "Planning", "Payments", 2), (3, "Reorganization follow-up", "HR", 1),
            (4, "Blocked: draft announcement", "Alone", 2), (5, "Handover of the org chart", "Kim", 1),
            (6, "Blocked: draft announcement", "Alone", 2), (7, "Incident review", "Payments", 1),
            (8, "Wording check", "HR", 1), (9, "Blocked: draft announcement", "Alone", 3),
        ]),
        "told": _told([
            (1, "His manager", "Tom", "On Monday, data and tools move to Kim. You keep payments."),
            (4, "HR", "Tom", "Keep it to as few people as you can."),
            (5, "Tom", "Kim", "Who is on which team, and the open projects."),
            (6, "Tom", "Priya", "Payments stays with me. Nothing changes for your team."),
            (7, "Gus", "Tom", "I hear something is moving. Should I still start the month-end file?"),
            (7, "Tom", "Gus", "Yes, carry on as normal."),
        ]),
    },
    "ines": {
        "changes": _changes(INES, "asked_by"),
        "calendar": _calendar([
            (0, "Team planning", "Platform", 2), (1, "Ticket queue review", "Platform", 1),
            (2, "Executive meeting: incidents", "Head of product, CFO, CTO", 1), (3, "One-to-ones", "Noor, Pat", 2),
            (4, "Vendor call", "Cloud account", 1), (5, "Ticket queue review", "Platform", 1),
            (6, "Hiring plan draft", "Alone", 2), (7, "Executive meeting: budget", "Head of product, CFO, CTO", 1),
            (8, "One-to-ones", "Quin, Rosa, Sid", 3), (9, "Hiring plan draft", "Alone", 2),
        ]),
        "told": _told([
            (2, "Ines", "Executives", "Uptime held. One incident, closed the same day."),
            (5, "Head of product", "Ines", "What is it your team is working on, exactly?"),
            (6, "Ines", "Head of product", "A lot of tickets. I can send you the board."),
            (7, "Ines", "Executives", "The ticket queue is up. We are stretched."),
            (7, "CFO", "Ines", "Platform cost went up again. What did we get?"),
        ]),
    },
}
