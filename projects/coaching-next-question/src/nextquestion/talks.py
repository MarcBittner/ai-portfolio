"""The three conversations, written in advance. {name} stands for a figure that engine.py counts from the record."""


def _option(say, effect, surfaces=False):
    return {"say": say, "effect": effect, "surfaces": surfaces}


def _step(step, day, sign, next_first):
    return {"step": step, "day": day, "sign": sign, "next_first": next_first}


def _smaller(step, day, sign):
    return {"step": step, "day": day, "sign": sign}


def _later(outcome, *lines, smaller=None):
    later = {"outcome": outcome, "lines": [x if i % 2 == 0 else ("coach", x) for i, x in enumerate(lines)]}
    if smaller:
        later["smaller"] = smaller
    return later


NADIA = {
    "name": "Nadia",
    "role": "New director of engineering",
    "brief": "Wants a faster team. Still approves nearly every code change herself.",
    "goal": "I want a faster team. Things take too long to get out, and I'd like that fixed this quarter.",
    "opening": "I've sent you our last two weeks. Where do you want to start?",
    "points": [
        {
            "a": _option("When you say faster, what would you see in a normal week that you don't see now?",
                         "Asks for the goal as something that can be seen, and leaves the cause open.", True),
            "b": _option("I see {by_her} of the {total} changes were approved by you. Could some of the waiting be "
                         "on your desk?",
                         "Puts a count on the table with the answer already attached, so the reply is about "
                         "that answer."),
            "c": _option("I'd hand approval for one area to your strongest engineer this week.",
                         "Offers a way forward before the problem has been described in the leader's words."),
        },
        {
            "a": _option("What would have to be true for you to let a change go out without reading it?",
                         "Asks for the condition behind the habit, and assumes there is a sensible one.", True),
            "b": _option("You asked the team to tag you on anything going to production. Could they tell you which "
                         "changes really need you?",
                         "Holds the leader's own message next to the goal. The question has a view in it, and the "
                         "view can be checked.", True),
            "c": _option("Write down what a safe change looks like, and let a second engineer approve anything "
                         "that fits.",
                         "Gives a sound method. It leaves open why the reading has stayed with one person."),
        },
        {
            "a": _option("What's the first decision you'll hand over, and who decides what after that?",
                         "Leaves the choice of what to hand over, and its size, with the leader."),
            "b": _option("Could Ravi approve the billing changes from Monday, and you look at them together on "
                         "Friday?",
                         "Proposes a whole arrangement that can be accepted with a single word."),
            "c": _option("Tell the team on Monday that they approve each other's changes, and you only see the "
                         "risky ones.",
                         "Names a large change and a date. Which changes count as risky is still undecided."),
        },
    ],
    "answers": [
        {
            "a": "I'd see a change go out the day it's written. Honestly? The team writes quickly. Then a lot of it "
                 "sits until I get to it, sometimes late at night.",
            "b": "Some of it, sure. But I'm not going to rubber-stamp things. I'd rather be slow than break billing.",
            "c": "I've thought about that. Ravi could probably take billing. But if something breaks, it's still my "
                 "name on it.",
        },
        {
            True: {
                "a": "I'd have to know that whoever approves it would stop where I would. I've never said where that "
                     "is. I just read everything, because my VP wants to hear about any billing outage from me.",
                "b": "No, they couldn't. I told them to tag me on everything. I also told Ravi billing was his, and "
                     "then approved {ravi_billing} of his billing changes myself.",
                "c": "That would help. I could write it. I'm less sure I'd stay out of it once it's written.",
            },
            False: {
                "a": "Huh. I'd have to know someone else would stop where I would, and I've never said where that is. "
                     "My VP wants to hear about any billing outage from me, so I read it all.",
                "b": "No. I told them to tag me on everything. So they do, and the ones with real risk look the same "
                     "as the rest. I answer to my VP for billing, and I've never sorted what that needs.",
                "c": "Sure, I can write a checklist. I've got a template from my last job somewhere.",
            },
        },
        {
            True: {
                "a": "Billing, except what changes what a customer is charged. Ravi decides the rest on his own. "
                     "Charging changes stay with me. We look at the week together on Friday.",
                "b": "Yes, Ravi can take billing from Monday. I'd want to still see anything that changes a charge.",
                "c": "Okay. I'll tell them Monday. We can work out what counts as risky as we go.",
            },
            False: {
                "a": "I could let Chen's admin screens go to Ravi. Those are low stakes. I'll tell them both.",
                "b": "Sure. Let's try it.",
                "c": "That makes sense. I'll put it on the team agenda.",
            },
        },
    ],
    "note_goal": "A faster team: a change goes out soon after it's written.",
    "behind": {
        True: "Writing is not the slow part. Changes you approved typically waited {wait_her} hours. The others "
              "typically waited {wait_other} hours. You read nearly all of them because you answer to your VP for billing, and nobody has "
              "said which changes need you.",
        False: "Not clear yet. We talked about ways to go faster. We did not get to what keeps the approvals with "
               "you, although {over_day} changes waited more than a day for yours.",
    },
    "steps": {
        (True, "a"): _step(
            "Ravi decides on billing changes alone, except what changes a customer's charge. Those stay with me. We "
            "look at the week together on Friday.",
            "Monday", "Ravi approves a billing change and I hear about it on Friday, not before.",
            "What did Ravi decide without you, and what did you want to take back?"),
        (True, "b"): _step(
            "Ravi takes billing approvals from Monday. I still see anything that changes a charge.",
            "Monday", "Billing changes go out without waiting for me.",
            "When did something reach you that Ravi could have decided?"),
        (True, "c"): _step(
            "I tell the team they approve each other's changes and I see only the risky ones.",
            "Monday", "Changes stop queuing for me.",
            "How did people decide what was risky enough to bring to you?"),
        (False, "a"): _step(
            "Ravi approves Chen's admin changes instead of me.",
            "Tomorrow, Friday", "I don't get asked about an admin screen next week.",
            "What changed for the team once the admin screens went to Ravi?"),
        (False, "b"): _step(
            "We try Ravi approving billing.",
            "Monday", "Ravi has approved some.", "How did it go with Ravi and billing?"),
        (False, "c"): _step(
            "I'll talk peer approval through at the team meeting.",
            "Monday", "We've talked about it.", "Where did the conversation about approvals get to?"),
    },
    "later": {
        (True, "a"): _later(
            "kept",
            "Ravi approved most of billing. There was a rollback on Tuesday, and my hand was on the button to take "
            "it all back. I asked him what he'd change instead, and we went through it Friday.",
            "What do you want to hand over next, now that you've sat through a mistake?",
            "The checkout changes, probably. Jo is ready."),
        (True, "b"): _later(
            "half",
            "He did approve them. Then a bad release went out, and now he approves and I read them after him. So "
            "it's faster than it was, and I'm still in it.",
            "Which of those second reads changed anything?",
            "I'd have to look. I don't think many.",
            "What would you need to agree with Ravi to stop the second read?",
            "What he checks before he approves. We've never gone through one together."),
        (True, "c"): _later(
            "half",
            "I said it. The small ones go through now. Everything in billing still comes to me, because people "
            "aren't sure it isn't risky.",
            "What could you name, with Ravi, as clearly not risky?",
            "Wording and screens. Anything that doesn't touch money."),
        (False, "a"): _later(
            "kept",
            "Ravi's approving the admin ones. It's fine. It hasn't made anything noticeably faster.",
            "Where is the waiting you'd most want gone?",
            "Billing. Ravi's work sits on me."),
        (False, "b"): _later(
            "not",
            "I meant to. He asked, something broke in checkout that week, and I went back to reading everything.",
            "That sounds like a full week. What got in the way of letting him take the first one?",
            "I didn't know what I'd say to my VP if he got it wrong.",
            "Let's make it small enough to say that sentence about.",
            smaller=_smaller("Ravi approves one billing change that doesn't touch a charge, and tells me after.",
                             "Friday", "It goes out and I read it afterwards.")),
        (False, "c"): _later(
            "not",
            "It was on the agenda. We ran out of time, and it moved to next week.",
            "That happens. What got in the way of starting it?",
            "I don't think I know yet what I'm asking them to do.",
            "What is one kind of change you'd be fine not seeing?",
            "Wording changes in the emails.",
            smaller=_smaller("Mika's wording changes go out with a teammate's approval, not mine.",
                             "Tomorrow", "One goes out that I hadn't seen.")),
    },
}

TOM = {
    "name": "Tom",
    "role": "Director of engineering in a reorganization",
    "brief": "On Monday his group will be split up. Wants the right words for the announcement.",
    "goal": "I need the right words for Monday. My group is being split in a reorganization, and I don't want the "
            "announcement to land badly.",
    "opening": "I've got a draft. Can you help me get the wording right?",
    "points": [
        {
            "a": _option("What do you want people to be able to do on Monday afternoon, after they've heard it?",
                         "Moves from the words to what the words are for, and leaves the answer open.", True),
            "b": _option("Have Omar and Lena heard this yet? I'd guess no wording will help much if they haven't.",
                         "Names the leads and suggests the answer. It is direct, and it can be checked in the "
                         "calendar.", True),
            "c": _option("Say what changes, why, what stays the same, and when each person hears their own part.",
                         "Meets the request as asked, with a clear outline. The draft stays the subject."),
        },
        {
            "a": _option("If Lena hears this for the first time in that room, what happens in the weeks after?",
                         "Asks the leader to picture the cost for one named person.", True),
            "b": _option("Would it be fair to say the announcement is the part you're more comfortable with?",
                         "Offers a reading of the leader to agree or disagree with."),
            "c": _option("Talk to the leads before the room hears it, even if HR wants it tight.",
                         "States plainly what to do. It leaves the reason it hasn't happened unexplored."),
        },
        {
            "a": _option("Between now and Monday, what's the one conversation you'll have first, and when?",
                         "Asks for a step and a time, and leaves the choice of both with the leader."),
            "b": _option("Here's what I'd do: see Omar and Lena tomorrow, one at a time, before you write another "
                         "word.",
                         "Gives advice that fits the time left, without first asking whether it is wanted."),
            "c": _option("There isn't much time. May I tell you what I would do?",
                         "Asks before advising, so the advice is something the leader has chosen to hear."),
        },
    ],
    "answers": [
        {
            "a": "Know who they report to and what they're working on Tuesday. Omar and Lena need more than that, "
                 "they're losing their people. I haven't actually sat down with them.",
            "b": "Not yet. HR asked me to keep it tight, and I've been working on the draft.",
            "c": "That's a good shape. I've blocked time to draft {drafts} times, and I didn't have it laid out "
                 "like that.",
        },
        {
            True: {
                "a": "She stops trusting what I tell her. And she has people with unfinished work who'd hear it at "
                     "the same moment she does.",
                "b": "Maybe. I'm a careful writer. I can also see that I haven't booked either of them.",
                "c": "I know. HR said as few people as possible, and I let that cover {leads} people it shouldn't.",
            },
            False: {
                "a": "She'd be blindsided. So would Omar. I've had {drafts} slots for the draft and no meeting with "
                     "either of them. The draft is the easier part.",
                "b": "I don't think so. The wording is what people will quote back at me.",
                "c": "Sure. I'll try to give them a heads-up.",
            },
        },
        {
            True: {
                "a": "Lena, tomorrow morning. She has more of the unfinished work. Omar I'll try to catch before "
                     "Monday.",
                "b": "Yes. That makes sense. Absolutely, I'll try to catch them.",
                "c": ["Please.",
                      ("coach", ("I'd see Omar and Lena tomorrow, one at a time. Tell them what they lose and what you "
                                "don't know yet, and ask what breaks. Then finish the draft.")),
                      ("Tomorrow works. Lena first, then Omar. I'll bring the list of unfinished changes, there are "
                      "{open_moving} that move.")],
            },
            False: {
                "a": "I suppose my manager. Tomorrow, to check the wording.",
                "b": "Makes sense. I'll see what the day looks like.",
                "c": ["Go ahead.",
                      ("coach", ("I'd see Omar and Lena tomorrow, one at a time. Tell them what they lose and what you "
                                "don't know yet, and ask what breaks. Then finish the draft.")),
                      "Okay. I can probably get a short slot with Omar. Lena's day is full."],
            },
        },
    ],
    "note_goal": "An announcement on Monday that does not damage trust.",
    "behind": {
        True: "The wording was standing in for the conversations with Omar and Lena. Between them they lead the people "
              "who move, and {open_moving} of those people's changes are unfinished.",
        False: "Not clear yet. We stayed close to the draft. Meetings in your calendar with Omar or Lena since you "
               "were told: {lead_meetings}. We did not get to why.",
    },
    "steps": {
        (True, "a"): _step(
            "I see Lena first, then try for Omar before Monday.",
            "Tomorrow, Friday", "Lena can tell me what breaks before Monday.",
            "What did Omar hear, and from whom?"),
        (True, "b"): _step(
            "I'll try to catch Omar and Lena.",
            "Before Monday", "They aren't surprised.", "How did Omar and Lena take it?"),
        (True, "c"): _step(
            "I see Lena and then Omar, one at a time, with the list of unfinished work. I finish the draft after.",
            "Tomorrow, Friday", "Each of them has told me what breaks, before anyone else hears.",
            "What did they tell you would break, and what have you done with it?"),
        (False, "a"): _step(
            "I check the wording with my manager.",
            "Tomorrow, Friday", "My manager signs off on the draft.",
            "Who was surprised on Monday, and by what?"),
        (False, "b"): _step(
            "I'll see whether I can catch the leads.",
            "Before Monday", "Nobody is upset.", "How did Monday go for Omar and Lena?"),
        (False, "c"): _step(
            "I take a short slot with Omar, and try for Lena before Monday.",
            "Tomorrow, Friday", "Both of them hear it from me first.", "Who heard it from you first?"),
    },
    "later": {
        (True, "c"): _later(
            "kept",
            "I saw them both on Friday. Lena was angry for a while, and then she listed everything that would stall. "
            "Monday was quiet. Two weeks on, both handovers have owners.",
            "What do they need from you now that the split has happened?",
            "Lena wants a say in who takes the load job. I think she should have it."),
        (True, "a"): _later(
            "half",
            "I saw Lena, and that went well. I didn't get to Omar. He heard it in the room, and he's been short "
            "with me since.",
            "What do you want Omar to know that he doesn't yet?",
            "That leaving him out wasn't a judgment about him.",
            "When could you tell him that?",
            "Tomorrow. I'll ask him for half an hour."),
        (True, "b"): _later(
            "not",
            "I didn't catch them. Friday filled up. They both heard it on Monday with everyone else.",
            "What got in the way on Friday?",
            "I hadn't put a time on it. And I didn't know how to start.",
            "Let's find a first sentence and a time, and leave the rest.",
            smaller=_smaller("I ask Lena for a short talk and open with: I should have told you before Monday.",
                             "Tomorrow", "The time is in both our calendars today.")),
        (False, "a"): _later(
            "kept",
            "My manager liked the draft. The announcement was clear. Afterward Lena asked me why she found out "
            "with everyone else.",
            "What would you like to do about Lena's question?",
            "Answer it properly. I haven't yet."),
        (False, "c"): _later(
            "half",
            "Omar did, and it helped: he flagged a deadline I'd missed. I never got to Lena. She heard it in the room.",
            "What is Lena's side of it, as far as you know?",
            "I don't know. I haven't asked her."),
        (False, "b"): _later(
            "not",
            "I didn't catch them beforehand. The announcement went out as planned, and they heard it with everyone "
            "else.",
            "It was a tight few days. What got in the way of seeing them?",
            "I kept fixing the draft. It was something I could finish.",
            "What is the smallest thing you could start with either of them now?",
            smaller=_smaller("I ask Omar what has stalled for his people since Monday, and only listen.",
                             "Tomorrow", "I have his list written down.")),
    },
}

INES = {
    "name": "Ines",
    "role": "Vice president, platform engineering",
    "brief": "Her team runs the shared systems other teams build on. Wants more people; her peers can't say what it does.",
    "goal": "I need more people. My team is drowning, planning is coming, and I want help making the case.",
    "opening": "My team keeps the shared systems the other teams build on. How do I get the executives to pay for it?",
    "points": [
        {
            "a": _option("If you got the people, what would your head of product notice that they can't get now?",
                         "Asks for the case from the other side of the table, without saying what is there.", True),
            "b": _option("Do you think the other executives could say today what your team does for them?",
                         "Carries its answer inside it. A leader can grant it and move past it."),
            "c": _option("Bring numbers: how much work other teams ask of you, and how long it waits.",
                         "Gives useful material for the request. Whether the listener knows the team stays "
                         "unasked."),
        },
        {
            "a": _option("What have you told the other executives lately, and what do you think they took from it?",
                         "Asks for both what was sent and how it arrived.", True),
            "b": _option("What you sent them was about uptime and tickets. Could that be why they hear a cost and not "
                         "a service?",
                         "Looks at the updates themselves and proposes a cause that can be argued with.", True),
            "c": _option("Before you ask for anyone, get one executive to say what your team did for them.",
                         "Sets a useful test as an instruction, before the reason for it is on the table."),
        },
        {
            "a": _option("What's one thing you'll do before planning, and how will you know it landed?",
                         "Asks for a step and its proof, both in the leader's words."),
            "b": _option("Could you take your head of product through what your team shipped for product?",
                         "Offers a specific meeting that only needs a yes."),
            "c": _option("Write a short page on what each team got from you this month, and send it before you ask "
                         "for anyone.",
                         "Names an output and its timing. The reader's own question is not part of it yet."),
        },
    ],
    "answers": [
        {
            "a": "Things they ask for would arrive when they need them. Though... I'm not sure they know which of "
                 "the things they get now come from us.",
            "b": "Probably not. That's partly on them. They only call when something is down.",
            "c": "Good. I can pull that. {asked} of {total} changes were asked for by other teams, and {long} of "
                 "those waited more than two days. That's the case right there.",
        },
        {
            True: {
                "a": "Uptime and the ticket queue, in {updates} updates. I think they took away that we're busy and "
                     "expensive. The CFO asked what they got for the money.",
                "b": "Yes, it could. I sent {updates} updates and not one says what product, payments or data got "
                     "from us.",
                "c": "I could ask the head of product. They did ask me what we're working on, and I offered to send "
                     "the board.",
            },
            False: {
                "a": "Uptime and tickets. What they took from it... that we're a queue. Nothing I sent says what any "
                     "team got.",
                "b": "Huh. I reported what I get measured on. I never wrote down what product or payments got.",
                "c": "I could. I don't expect it to change the head count math, though.",
            },
        },
        {
            True: {
                "a": "I'll ask the head of product what they'd have lost this month without us, and tell them what "
                     "I'd have said. It landed if they can repeat it at planning.",
                "b": "Yes. I'll take them through it: preview sites, error alerts, the signup page. Then I ask what "
                     "they need next.",
                "c": "I'll write the page and send it to all of them before planning.",
            },
            False: {
                "a": "I'll finish the hiring plan with the queue numbers. It landed if it gets approved.",
                "b": "Sure, I can set that up.",
                "c": "Fine. I'll add it to the hiring plan as an appendix.",
            },
        },
    ],
    "note_goal": "Enough people for the platform team, agreed in planning.",
    "behind": {
        True: "The others cannot yet say what they get from your team. Your updates were about uptime and tickets, "
              "and {team_news} of them said what another team received. A request for people reads as cost until "
              "that changes.",
        False: "Not clear yet. We worked on the request itself. We did not get into what your updates have "
               "told the other executives.",
    },
    "steps": {
        (True, "a"): _step(
            "I ask the head of product what they'd have lost without us, and listen before I tell.",
            "Tuesday", "They can name something we did, in their own words, at planning.",
            "What did they say they'd have lost?"),
        (True, "b"): _step(
            "I take the head of product through what we shipped for product and ask what they need next.",
            "Tuesday", "They bring up a need of theirs that depends on us.",
            "What did your head of product ask for afterwards?"),
        (True, "c"): _step(
            "I send all the executives a short page on what each team got from us.",
            "Friday", "Someone replies about the content.", "Who replied, and what did they pick up?"),
        (False, "a"): _step(
            "I finish the hiring plan with the queue numbers.",
            "Friday", "The plan gets approved.", "What questions came back on the plan?"),
        (False, "b"): _step(
            "I set up a walk-through with product.",
            "Next week", "The meeting happens.", "What came out of the time with product?"),
        (False, "c"): _step(
            "I add a page per team to the hiring plan as an appendix.",
            "Friday", "It's in the document.", "Who read the appendix?"),
    },
    "later": {
        (True, "a"): _later(
            "kept",
            "They said preview sites, which I nearly didn't count. At the planning meeting they brought it up "
            "themselves, before I did.",
            "Who else needs to be able to do that?",
            "The CFO. I think the head of product will help me."),
        (True, "b"): _later(
            "kept",
            "I did it. They had no idea the error alerts were ours. They've asked for a regular slot.",
            "What do you want the other executives to hear from them, and from you?",
            "From them, what it unblocks. From me, what we can't get to."),
        (True, "c"): _later(
            "half",
            "I sent it. The CFO said thanks. I don't know if anyone else read it.",
            "Whose reading of it matters most before planning?",
            "Product. I should sit down with them."),
        (False, "a"): _later(
            "half",
            "The plan is finished and it's a good document. It got 'let's revisit next quarter'.",
            "What do you think they would need to hear to say yes?",
            "I'm not sure they know what they'd be saying yes to."),
        (False, "b"): _later(
            "not",
            "I didn't set it up. The week went to the ticket queue.",
            "What got in the way of sending the invite?",
            "I didn't have anything to show them that wasn't a list of tickets.",
            "What is one thing your team did for them that you could say in a sentence?",
            "The preview sites.",
            smaller=_smaller("I tell the head of product, in one message, what the preview sites are for and ask if "
                             "they use them.", "Tomorrow", "They answer.")),
        (False, "c"): _later(
            "not",
            "The appendix never got written. The plan went in without it.",
            "That's all right. What got in the way?",
            "It was a lot of pages for something I doubted anyone would read.",
            "Which one team would you write a few lines for?",
            "Payments.",
            smaller=_smaller("I write a few lines on what payments got from us and send them to their lead.",
                             "Friday", "The lead tells me what I left out.")),
    },
}

TALKS = {"nadia": NADIA, "tom": TOM, "ines": INES}
