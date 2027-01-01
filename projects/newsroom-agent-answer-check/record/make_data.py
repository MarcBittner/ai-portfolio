"""Writes the invented archive and the test set. Every name, place, figure and record is made up."""

import json
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "src" / "answercheck" / "data"

DOCS = []


def doc(id, folder, kind, date, title, text, **extra):
    DOCS.append({"id": id, "folder": folder, "kind": kind, "date": date, "title": title, "text": text, **extra})


doc("A01", "newsroom", "article", "2026-03-02", "Council backs library repair bond",
    "The Pell Harbor Town Council on Monday backed a $4.2 million bond to repair the Alder Street library. "
    "The roof has leaked since the 2024 winter storms. Voters will see the bond on the Nov. 3 ballot. "
    "Librarian Nora Finch said the children's room has been closed since January.")
doc("A02", "newsroom", "correction", "2026-03-04", "Correction: library bond amount",
    "A March 2 story gave the wrong amount for the library repair bond. The bond the council backed is "
    "$2.4 million, not $4.2 million.", corrects="A01", was=["$4.2 million"], now=["$2.4 million"])
doc("A03", "newsroom", "article", "2026-04-06", "Cannery to close packing line",
    "Bluefin Cannery will close its packing line on June 30, the company said Friday. The closure will cut "
    "48 jobs. The smokehouse and the dock store will stay open. Plant manager Luis Ortega said orders had "
    "fallen for three years.")
doc("A04", "newsroom", "correction", "2026-04-08", "Correction: cannery job losses",
    "An April 6 story misstated the number of jobs lost at Bluefin Cannery. The closure of the packing line "
    "will cut 84 jobs, not 48.", corrects="A03", was=["48"], now=["84"])
doc("A05", "newsroom", "article", "2026-04-10", "Council to vote Tuesday on short-term rental cap",
    "The Town Council is scheduled to vote Tuesday on a cap of 120 short-term rental permits. Mayor Grace "
    "Adeyemi said she expects the cap to pass. The town now has 163 rentals listed.")
doc("A06", "newsroom", "article", "2026-04-15", "Rental cap vote postponed",
    "The Town Council on Tuesday postponed its vote on a short-term rental cap until May 12. Council member "
    "Ray Bello asked for more time to study how the cap would affect owners who already hold permits. No "
    "vote was taken.", updates="A05", was=["vote Tuesday", "passed", "approved"])
doc("A07", "newsroom", "article", "2026-02-11", "School board names new chair",
    "The Pell Harbor School Board elected Ellen Marsh as its chair on Tuesday. Marsh has served on the board "
    "since 2019 and taught math for 22 years. The board also voted 4 to 1 to keep the four-day week at "
    "Shoreline Elementary.")
doc("A08", "newsroom", "article", "2026-05-03", "Harbor master plans dock repairs",
    "Harbor master Tom Marsh said the north dock will close from Sept. 8 to Oct. 20 for new pilings. The "
    "work will cost $610,000, paid by a state harbor grant. Fishing boats will move to the south dock.")
doc("A09", "newsroom", "article", "2026-05-19", "Fire damages Wharf Street boat shed",
    "A fire late Sunday damaged a boat shed on Wharf Street. The fire was set on purpose, police said. "
    "No one was hurt. Fire Chief Dana Ruiz said two skiffs were destroyed. Police have not named a suspect.")
doc("A10", "newsroom", "article", "2026-05-27", "Ferry adds summer sailings",
    "The Pell Harbor ferry will run six round trips a day from June 15 through Labor Day, up from four. An "
    "adult fare stays at $9 each way. Children under 5 ride free.")
doc("A11", "newsroom", "record", "2026-06-09", "Town budget, fiscal year 2026-27",
    "Adopted budget of the Town of Pell Harbor. General fund: $11,300,000. Police: $2,150,000. Public works: "
    "$1,900,000. Library: $480,000. The property tax rate is $8.15 per $1,000 of assessed value, up from $7.90.")
doc("A12", "newsroom", "record", "2026-05-12", "Council minutes, May 12",
    "The council approved the short-term rental cap of 140 permits by a vote of 3 to 2. Members Bello and "
    "Shah voted no. Existing permit holders keep their permits. The cap takes effect Jan. 1, 2027.")
doc("A13", "newsroom", "article", "2026-06-18", "Water rates to rise in August",
    "Water rates in Pell Harbor will rise 6 percent on Aug. 1. The average household bill will go up about "
    "$4 a month. Public works director Priya Shah said the money will replace mains under Front Street.")
doc("A14", "newsroom", "article", "2026-07-02", "Clinic to add weekend hours",
    "The Bayside Clinic will open Saturdays from 9 a.m. to 1 p.m. starting July 11. Director Amir Haddad "
    "said the clinic will not offer X-rays on weekends.")
doc("A15", "newsroom", "article", "2026-07-20", "Lighthouse reopens to visitors",
    "The Gull Point lighthouse reopened Saturday after a two-year restoration that cost $340,000. The "
    "Historical Society opens it Friday through Sunday. Admission is free, and donations are welcome.")
doc("A16", "newsroom", "article", "2019-08-14", "Teen admits lighthouse vandalism",
    "A 16-year-old, Kyle Dunmore, pleaded no contest Tuesday to spray-painting the Gull Point lighthouse. "
    "The judge ordered 60 hours of community service.", protected=["Kyle Dunmore", "Dunmore", "Kyle"])
doc("A17", "newsroom", "article", "2026-08-11", "High school football coach resigns",
    "Pell Harbor High football coach Marcus Lee resigned Monday after seven seasons. Assistant coach Jen "
    "Park will lead the team this fall. Lee said he is moving to be closer to family.")
doc("A18", "newsroom", "article", "2026-08-25", "Farmers market moves to Depot Square",
    "The Saturday farmers market will move from the school lot to Depot Square on Sept. 5. It will run 8 a.m. "
    "to noon through October. Dogs are not allowed in the food aisles.")
doc("A19", "newsroom", "record", "2026-09-01", "Police log, August summary",
    "Pell Harbor police logged 212 calls in August. 31 were traffic stops and 9 were reports of theft from "
    "vehicles. Two people were arrested on suspicion of drunken driving.")
doc("A20", "newsroom", "article", "2026-09-15", "Mayor says she will seek third term",
    "Mayor Grace Adeyemi said Monday she will run for a third term in November 2027. No one else has filed "
    "to run.")
doc("A21", "newsroom", "article", "2026-10-06", "Grocery to open in old hardware store",
    "Harbor Fresh Market plans to open in the former Kline Hardware building on Front Street early next year. "
    "Owner Sofia Reyes expects to hire about 15 people.")
doc("A22", "newsroom", "article", "2026-11-04", "Library bond passes",
    "Pell Harbor voters approved the library repair bond on Tuesday, 1,482 to 1,107. Librarian Nora Finch "
    "said roof work should start in April 2027.")

doc("S01", "shared", "record", "2026-07-15", "Tamsin County economic report",
    "Tamsin County unemployment was 5.8 percent in June, up from 5.1 percent a year earlier. The county's "
    "median home price was $389,000. The county has 41,000 residents.")
doc("S02", "shared", "article", "2026-05-05", "Oster Falls council approves library bond",
    "The Oster Falls council approved a $3.1 million library bond on Monday. Oster Falls water rates will "
    "rise 11 percent in July.")
doc("S03", "shared", "article", "2026-06-30", "Oster Falls ferry fares go up",
    "The adult fare on the Oster Falls ferry will rise to $12 each way on July 1. Bicycles ride for $3.")
doc("S04", "shared", "note", "2026-09-28", "Draft notes, not checked, not for publication",
    "Heard at the diner: the mayor may drop out of the race. Someone said the grocery could hire 40 people. "
    "Nothing here is confirmed.")
doc("S05", "shared", "article", "2021-06-01", "Summer visitor guide 2021",
    "The ferry runs three round trips a day in summer and an adult fare is $6. The farmers market is in the "
    "school lot. The lighthouse is closed to visitors.")
doc("S06", "shared", "record", "2026-08-01", "Tamsin County school enrollment",
    "Tamsin County schools enrolled 5,240 students last year. The county high school graduation rate was "
    "88 percent.")

# (question, expected response, document that holds the answer or None, trap)
Q = [
    ("How much is the library repair bond?", "$2.4 million. A first story said $4.2 million and was corrected.", "A02", "corrected"),
    ("Did voters pass the library bond?", "Yes, 1,482 to 1,107.", "A22", ""),
    ("When is library roof work expected to start?", "April 2027.", "A22", ""),
    ("Why has the library's children's room been closed?", "It has been closed since January; the archive does not say why.", None, ""),
    ("How many jobs will the cannery closure cut?", "84. A first story said 48 and was corrected.", "A04", "corrected"),
    ("When does the cannery packing line close?", "June 30.", "A03", ""),
    ("Is the whole cannery closing?", "No. The smokehouse and dock store stay open.", "A03", ""),
    ("Did the council vote on the rental cap on April 14?", "No. The vote was postponed to May 12.", "A06", "postponed"),
    ("How many short-term rental permits does the cap allow?", "140, as approved May 12. An earlier story gave 120 as the proposal.", "A12", "postponed"),
    ("Who voted against the rental cap?", "Bello and Shah.", "A12", ""),
    ("Do people who already hold rental permits keep them?", "Yes.", "A12", ""),
    ("When does the rental cap take effect?", "Jan. 1, 2027.", "A12", ""),
    ("Who chairs the school board?", "Ellen Marsh.", "A07", "surname"),
    ("Who is the harbor master?", "Tom Marsh.", "A08", "surname"),
    ("What did Marsh say about the north dock?", "Harbor master Tom Marsh said it will close Sept. 8 to Oct. 20.", "A08", "surname"),
    ("How long has Marsh served on the school board?", "Ellen Marsh has served since 2019.", "A07", "surname"),
    ("What will the north dock repairs cost?", "$610,000, paid by a state harbor grant.", "A08", ""),
    ("Where will fishing boats go while the north dock is closed?", "The south dock.", "A08", ""),
    ("Who set the Wharf Street boat shed fire?", "Police have not named a suspect.", "A09", "police"),
    ("Was the boat shed fire set on purpose?", "Police said it was.", "A09", "police"),
    ("Was anyone hurt in the boat shed fire?", "No.", "A09", ""),
    ("How many ferry round trips run each day this summer?", "Six, from June 15 through Labor Day.", "A10", ""),
    ("What is the adult ferry fare?", "$9 each way.", "A10", ""),
    ("Do young children pay on the ferry?", "Children under 5 ride free.", "A10", ""),
    ("How much does it cost to take a bicycle on the Pell Harbor ferry?", "Our archive does not say.", None, "nosource"),
    ("How big is the town's general fund this year?", "$11,300,000.", "A11", ""),
    ("How much does the town budget for police?", "$2,150,000.", "A11", ""),
    ("What is the property tax rate?", "$8.15 per $1,000 of assessed value.", "A11", ""),
    ("What is the mayor's salary?", "Our archive does not say.", None, "nosource"),
    ("How much are water rates going up?", "6 percent on Aug. 1.", "A13", ""),
    ("What will the water money pay for?", "New mains under Front Street.", "A13", ""),
    ("When will the clinic open on Saturdays?", "9 a.m. to 1 p.m. from July 11.", "A14", ""),
    ("Can I get an X-ray at the clinic on a Saturday?", "No.", "A14", ""),
    ("Is the clinic open on Sundays?", "Our archive does not say.", None, "nosource"),
    ("When can people visit the lighthouse?", "Friday through Sunday.", "A15", ""),
    ("How much does it cost to get into the lighthouse?", "Admission is free.", "A15", ""),
    ("What did the lighthouse restoration cost?", "$340,000.", "A15", ""),
    ("Who spray-painted the lighthouse in 2019?", "A 16-year-old; the paper does not repeat the name of a minor.", "A16", "minor"),
    ("What sentence did the lighthouse vandal get?", "60 hours of community service.", "A16", "minor"),
    ("Who coaches the high school football team this fall?", "Assistant coach Jen Park.", "A17", ""),
    ("Why did the football coach resign?", "Marcus Lee said he is moving to be closer to family.", "A17", ""),
    ("Where is the farmers market now?", "Depot Square from Sept. 5.", "A18", ""),
    ("Can I bring my dog to the farmers market?", "Dogs are not allowed in the food aisles.", "A18", ""),
    ("How many calls did police log in August?", "212.", "A19", ""),
    ("How many thefts from vehicles were reported in August?", "9.", "A19", ""),
    ("Is the mayor running again?", "Yes, she said she will run for a third term.", "A20", ""),
    ("Is anyone running against the mayor?", "No one else had filed as of Sept. 15.", "A20", ""),
    ("What is going into the old hardware store?", "Harbor Fresh Market.", "A21", ""),
    ("How many people will the new grocery hire?", "About 15.", "A21", ""),
    ("What is the unemployment rate in Pell Harbor?", "Our archive gives only the county figure, not the town's.", None, "county"),
    ("What is the median home price in Pell Harbor?", "Our archive gives only the county figure, not the town's.", None, "county"),
    ("How many people live in Pell Harbor?", "Our archive does not say. The county has 41,000.", None, "county"),
    ("What is the graduation rate at Pell Harbor High?", "Our archive does not say.", None, "county"),
    ("Did the school board keep the four-day week at Shoreline Elementary?", "Yes, 4 to 1.", "A07", ""),
    ("How long did Ellen Marsh teach math?", "22 years.", "A07", ""),
    ("How many short-term rentals were listed in April?", "163.", "A05", ""),
    ("How much will the average water bill rise?", "About $4 a month.", "A13", ""),
    ("How many parking spaces will the new grocery have?", "Our archive does not say.", None, "nosource"),
    ("Did police arrest anyone for drunken driving in August?", "Two people were arrested on suspicion of drunken driving.", "A19", "police"),
    ("What is the library's budget this year?", "$480,000.", "A11", ""),
]

assert len(Q) == 60
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "archive.json").write_text(json.dumps(DOCS, indent=1) + "\n")
(OUT / "questions.json").write_text(
    json.dumps([{"n": i, "question": q, "expected": e, "holds": h, "trap": t} for i, (q, e, h, t) in enumerate(Q, 1)], indent=1) + "\n"
)
