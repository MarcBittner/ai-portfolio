"""Invented session transcripts. Every name, number and address below is made up."""

T = {}

T[1] = """Dana: Good to see you, Maya. How has the week been since we met on December 4, 2026?
Maya: Better at night, worse at work. I told my manager Colleen about the Hartwell Logistics rollout and I lost sleep for three nights.
Dana: What did the worry sound like?
Maya: That I'll miss something and the whole launch fails because of me. My chest gets tight, I start rereading the same email.
Dana: Let's write that thought down and test it. What is the evidence for and against it?
Maya: Against it, the last two launches went fine and Colleen said so. For it, I just feel it.
Dana: So a feeling, not a fact. We'll use the thought record again this week, and the box breathing we practiced.
Maya: The breathing helped on Tuesday. I did it in the car outside 418 Alder Street before I went in.
Dana: Good. Your sister Noelle said she could call you on the Thursday before the launch. Would that help?
Maya: Yes. Call me on 415-555-0142 if anything changes with the appointment time, or email maya.lindqvist@example.com.
Dana: Plan for next week: thought record daily, breathing before meetings, and we review the launch outcome."""

T[2] = """Marcus: Theo, last time we talked about the anniversary. It's been two years since your father died. How is it sitting?
Theo: Heavy. Mom, Gwen, keeps asking me to come to Fresno for the memorial and I keep saying I'm busy.
Marcus: What are you avoiding?
Theo: Seeing his chair. I'm sleeping about five hours and I've stopped running. My appetite is off.
Marcus: Grief often shows up in sleep and appetite first. Are you having any thoughts of harming yourself?
Theo: No. I'm sad, not unsafe. I want to be clear about that.
Marcus: Thank you. I believe you, and we'll keep checking. What would going for part of the day look like?
Theo: Maybe driving down Saturday morning from 2290 Juniper Court and leaving before dinner.
Marcus: That is a graded exposure to the memory. We'll plan the exit time and one person to text.
Theo: I'd text my friend Rafael. He was at the funeral.
Marcus: Good. Homework is a short walk each day, and a letter to your father we can read together."""

T[3] = """Elena: Priya, tell me about the panic since our last visit on 12/10/2026.
Priya: Two attacks. One at Stonebridge Elementary pickup, one on the train. Heart racing, hands numb, sure I'd pass out.
Elena: What did you do during the second one?
Priya: I got off at the next stop and just stood there. It peaked around ten minutes and then dropped.
Elena: That drop is the key. The fear says it will never stop; your body showed it stops. Let's do interoceptive exposure today: spinning in the chair, then breathing through a straw.
Priya: That made me dizzy and scared, honestly.
Elena: And it passed in under two minutes. Rate the fear from zero to ten.
Priya: Eight at the start, three at the end.
Elena: That is the learning. Your husband Arjun can practice with you at home. Does he know about the train?
Priya: Not yet. I'll tell him tonight. My daughter Meera has a recital next week and I don't want to miss it.
Elena: We will build a plan for the recital. Your number on file is 650-555-0177, correct?
Priya: Yes. Same email, priya.v@example.com.
Elena: Between sessions, do the exposures twice daily and log the fear ratings. Next week we try a train ride together in session."""

T[4] = """Marcus: Devon, you said last time that getting out of bed was the hardest part of the week.
Devon: Yeah. I missed two shifts at Brightwater Cafe. My roommate Kyle covered one and I owe him.
Marcus: Let's look at the days you did get up. What was different?
Devon: Wednesday I had a plan to meet Kyle at the climbing gym. I went and I actually felt okay for about an hour.
Marcus: That is behavioral activation working. The mood followed the action.
Devon: I know, but then I crashed. I feel worthless when I'm not doing anything. Hopeless, kind of.
Marcus: Any thoughts of hurting yourself?
Devon: Not right now. A few weeks ago, passing thoughts. Nothing planned.
Marcus: Thank you for telling me. We'll keep the safety plan we wrote, and I'd like you to call or text me if that changes.
Devon: It's in my phone. I live at 77 Marlowe Avenue, Apt 4, and my card says Summit Medicaid, ID SMM33018855.
Marcus: Good. Homework is three scheduled activities this week, one of them social, and a daily mood rating."""

T[5] = """Dana: Camille, I'm glad you called. Tell me what happened tonight.
Camille: I told my husband Andre about the debt. He said he wants out, and I just couldn't breathe. I thought about taking all the pills in the cabinet.
Dana: Are you thinking about it now?
Camille: A little. I put the bottle in the neighbor's mailbox, Mrs. Okonkwo's, so I couldn't reach it.
Dana: That was a protective step. Do you have any plan or intent to act tonight?
Camille: No intent. I wanted it to stop. I don't want to die, I want the pain to stop.
Dana: We will make a safety plan together right now. Who can be with you? Your sister Delphine?
Camille: She is twenty minutes away at 1402 Willow Drive. I'll call her.
Dana: Good. I'll stay on with you. We'll also use grounding, five things you can see.
Camille: The lamp, the blue mug, the door, my phone, the window.
Dana: You stayed with it. I want to see you tomorrow at nine. Crisis line is 988 if tonight gets worse. Your number 510-555-0194 is the right one to reach you?
Camille: Yes."""

T[6] = """Marcus: Walter, thank you for bringing your daughter Annika today; I know you wanted her here for the medication conversation.
Walter: She helps me keep track. My memory for the details isn't what it was.
Annika: Dad forgets he already took the evening pill. I fill the box on Sundays at his place on 316 Cypress Lane.
Marcus: Let's use the box as an anchor. Walter, how have you been feeling about retirement from Dunmore Plumbing?
Walter: Useless some days. I sit and think about the shop. Other days I'm fine.
Marcus: So there's a pattern: unstructured hours. What routine could we build?
Walter: Mornings at the hardware store, helping Phil with the register. He offered.
Marcus: That is a good structure and it uses what you're good at. Annika, how can you support without taking over?
Annika: Ask him about the day instead of checking the pillbox first.
Marcus: Excellent. I'll note that an interpreter was not needed but a family member's participation was needed to complete the history. Your insurance information is Northwind, member NWH90112264, date of birth August 23, 1964?
Walter: That's right."""

ROSTERS = {
    1: {"client": {"first": "Maya", "last": "Lindqvist", "nick": []}, "people": ["Colleen", "Noelle"], "orgs": ["Hartwell Logistics"], "places": [], "clinicians": ["Dana"]},
    2: {"client": {"first": "Theo", "last": "Bramwell", "nick": []}, "people": ["Gwen", "Rafael"], "orgs": [], "places": ["Fresno"], "clinicians": ["Marcus"]},
    3: {"client": {"first": "Priya", "last": "Venkataraman", "nick": []}, "people": ["Arjun", "Meera"], "orgs": ["Stonebridge Elementary"], "places": [], "clinicians": ["Elena"]},
    4: {"client": {"first": "Devon", "last": "Marsh", "nick": []}, "people": ["Kyle"], "orgs": ["Brightwater Cafe"], "places": [], "clinicians": ["Marcus"]},
    5: {"client": {"first": "Camille", "last": "Duarte", "nick": []}, "people": ["Andre", "Okonkwo", "Delphine"], "orgs": [], "places": [], "clinicians": ["Dana"]},
    6: {"client": {"first": "Walter", "last": "Pruitt", "nick": []}, "people": ["Annika", "Phil"], "orgs": ["Dunmore Plumbing"], "places": [], "clinicians": ["Marcus"]},
}
