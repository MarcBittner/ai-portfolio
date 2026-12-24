"""One invented week of booked meetings for a company that sells AI order entry to wholesalers."""
from datetime import date

from .models import Call


def _call(id, company, contact, title, industry, region, employees, day, meeting, transcript, invited=(), tries=None):
    return Call(id=id, company=company, contact=contact, title=title, industry=industry, region=region,
                employees=employees, invited=list(invited), call_date=date(2027, 1, day), meeting=meeting,
                transcript=transcript.strip(), tries=tries or {})


CALLS = [
    _call("bexley", "Bexley Catering Supply", "Dana Whitlock", "Customer service manager", "Wholesale", "United States",
          240, 7, "Mon 11 Jan, 14:00", """
Rep: Hi Dana, it's about the orders your customers send by email. Have you got two minutes?
Buyer: Two minutes, go on.
Rep: Most wholesalers your size lose about ten hours a week typing those orders in. Is that the same for you?
Buyer: Yeah, I guess so.
Rep: That adds up. Our AI reads the email and fills in the order, and your team only checks it.
Buyer: Okay, sounds interesting.
Rep: Would you be the one who signs off on something like this?
Buyer: Yes, that's my budget.
Rep: And when would you want it live?
Buyer: If we do it, before the summer season.
Rep: Great. Does Monday at 2 pm work for a demo?
Buyer: Monday at 2 works.
""", tries={"pain": ("Two people type every order in by hand, and by Friday we're a day behind.",
                     "Honestly, it works fine the way it is.")}),
    _call("harrow", "Harrow Fasteners", "Imran Sethi", "Operations director", "Wholesale", "United Kingdom", 180, 6,
          "Tue 12 Jan, 10:00", """
Rep: Hi Imran, how do orders from your trade customers reach your system today?
Buyer: By email mostly. Three of my people type them in by hand, all morning.
Rep: What does that cost you?
Buyer: We ship the wrong size about twice a week, and then we pay the freight both ways.
Rep: If you wanted to change that, who decides?
Buyer: That's my decision. Up to thirty thousand a year I sign it myself.
Rep: Is there a date you'd need it by?
Buyer: Before April, that's when the building season starts.
Rep: Then let's look at it with your own orders. Tuesday the 12th at 10?
Buyer: Tuesday at 10 works, send me the invite.
"""),
    _call("norwick", "Norwick Janitorial", "Beth Okafor", "Order desk lead", "Distribution", "United States", 310, 7,
          "Tue 12 Jan, 15:30", """
Rep: Hi Beth, who looks after the orders that come in as PDFs?
Buyer: That's my team. We can't keep up at month end, orders sit in the inbox for two days.
Rep: What happens to those customers?
Buyer: They call and complain, and some of them order somewhere else.
Rep: If we could take that off your desk, who would need to say yes?
Buyer: Our COO signs off on anything like this. I can only recommend it.
Rep: Understood. When would you want it sorted?
Buyer: By the end of March, before our new warehouse opens.
Rep: Tuesday at 3:30 pm for a demo?
Buyer: Yes, that works for me.
""", tries={"decider": ("Good idea, I'll bring her along.", "No, she can't join that day.")}),
    _call("tallow", "Tallow & Pine Furniture", "Grant Ellery", "Sales operations manager", "Manufacturing", "Canada",
          420, 5, "Wed 13 Jan, 11:00", """
Rep: Hi Grant, how do dealer orders get into your system?
Buyer: Somebody retypes them from a PDF. It's slow and we get complaints about wrong colours.
Rep: Do you use any tool for it today?
Buyer: We started with one last year. We're locked in with them until the end of September.
Rep: Would you be open to seeing how ours compares?
Buyer: Sure, happy to have a look.
Rep: And is it you who decides on that?
Buyer: Yes, it's my budget.
Rep: Would Wednesday at 11 work?
Buyer: Wednesday at 11 is fine.
"""),
    _call("ferro", "Ferro Valley Parts", "Lucia Marchetti", "Finance manager", "Distribution", "United States", 95, 6,
          "Wed 13 Jan, 16:00", """
Rep: Hi Lucia, I saw you're hiring two order clerks. Is the order desk under pressure?
Buyer: Very much. We lose about four hours a day on orders that come in as photos from the workshop.
Rep: What have you tried?
Buyer: Overtime, mostly. It costs us more than a clerk would.
Rep: Who would decide on a tool instead of a hire?
Buyer: The owner decides, but he listens to me on this.
Rep: Could he join us for the demo?
Buyer: He'll join, I already asked him.
Rep: When do you need an answer?
Buyer: By the end of January, or we hire.
Rep: Wednesday the 13th at 4 pm?
Buyer: See you Wednesday at 4.
"""),
    _call("quill", "Quill Street Paper", "Owen Tran", "General manager", "Distribution", "United States", 220, 8,
          "Thu 14 Jan, 09:30", """
Rep: Hi Owen, you're a paper distributor with about 220 people, is that right?
Buyer: That was before we sold the retail side. We're down to about 35 people now.
Rep: And how do orders come in?
Buyer: Email and phone. I type them in by hand myself in the evening.
Rep: So you'd decide on a tool like this yourself?
Buyer: Yes, that's my decision.
Rep: When would you want to start?
Buyer: Next month if it's cheap.
Rep: Thursday at 9:30?
Buyer: Thursday at 9:30 works.
"""),
    _call("dunmore", "Dunmore Packaging", "Priya Nair", "Head of operations", "Manufacturing", "United Kingdom", 540, 8,
          "Fri 15 Jan, 11:00", """
Rep: Hi Priya, how much of your order entry is still manual?
Buyer: Too much. We waste a full day every week on orders with the wrong part numbers.
Rep: Would you sign off on a tool that fixes that?
Buyer: I can approve it, yes, it's my budget.
Rep: Let me show you on Friday at 11, does that suit you?
Buyer: Just send me some information first, I'm walking into a meeting.
Rep: Sure, I'll send the invite as well.
Buyer: Okay, bye.
""", tries={"timing": ("In place by the end of June, that's when we switch our order system.",
                       "No idea, there's no rush."),
            "time": ("Yes, Friday at 11 works.", "Maybe, I'll see how the week goes.")}),
]
