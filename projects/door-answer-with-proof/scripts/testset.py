"""Write the 40 test questions and their answers, fixed before any checking code existed.

One line each: expected answer, evidence given, question.
"""
import json
from pathlib import Path

ITEMS = """
no|schedule,stair_label|Does the fire label on the stair door show the rating the schedule asks for?
no|schedule,spec,stair_door,stair_label|Is door D201 rated as the drawings require?
yes|stair_label|Does the label on the stair door edge say it is a fire door?
yes|schedule,stair_door|Does the stair door have a closer, as the schedule asks?
yes|spec,schedule,stair_door|Does the stair door have the exit side push bar the written rules call for?
yes|schedule,stair_door|Does the stair door have a window, as the schedule asks?
yes|plan,stair_door|Does the sign beside the stair door match the room name on the floor plan?
no|schedule,elec_door|Is the clear opening of door D202 at least the scheduled width?
no|plan,elec_door|Is the electrical room door opening as wide as the floor plan shows?
yes|schedule,elec_door|Does the electrical room door have a closer, as the schedule asks?
yes|spec,elec_door|Is the electrical room door held open in a way the written rules forbid?
yes|plan,elec_door|Does the sign beside the electrical room door match the floor plan?
yes|schedule,elec_door|Does the electrical room door have a lever handle, as scheduled?
no|schedule,store_door|Does the storage room door have the window the schedule asks for?
yes|schedule,store_door|Is the storage room door without a closer, as the schedule says?
yes|plan,store_door|Does the sign beside the storage room door match the floor plan?
yes|schedule,store_door|Does the storage room door have a lever handle, as scheduled?
no|spec,schedule,stair_label|Does the stair door label meet rule 2.2 of the written rules?
yes|plan,schedule|Do the floor plan and the door schedule give the same width for door D202?
yes|schedule|Does the schedule ask for a 90 minute rating on door D201?
no|schedule|Does the schedule ask for a fire rating on the storage room door?
yes|plan|Does the floor plan show door D203 opening from the storage room?
yes|spec|Do the written rules forbid wedges on doors that have closers?
yes|schedule|Does the schedule ask for a closer on the electrical room door?
no|schedule|Does the schedule ask for a push bar on the electrical room door?
yes|elec_door|Is something on the floor holding the electrical room door open?
no|store_door|Does the storage room door have a window in it?
yes|stair_door|Does the stair door have a push bar?
yes|schedule,store_door,elec_door|Is the storage room sign the one for the room the schedule gives door D203?
no|schedule,elec_door,store_door|Are the electrical room door and the storage room door both as wide as scheduled?
cannot_tell|schedule,spec,stair_door|Does the fire label on the stair door show the rating the schedule asks for?
cannot_tell|stair_label|Is the rating on the stair door label high enough for the drawings?
cannot_tell|schedule,spec,stair_door,stair_label|Does the stair door frame carry its own fire label?
cannot_tell|elec_door|Is the electrical room door as wide as the drawings ask?
cannot_tell|plan,schedule|Is the electrical room door propped open today?
cannot_tell|schedule,spec,stair_door,elec_door|Does the storage room door have the window the schedule asks for?
cannot_tell|spec,store_door|Does the schedule's closer column match what is on the storage room door?
cannot_tell|plan,stair_door|Does the stair door have the closer the drawings ask for?
cannot_tell|schedule,spec,stair_door,stair_label|Does the stair door latch shut by itself when let go?
cannot_tell|plan,schedule,spec,store_door|Is the storage room door painted the colour the written rules ask for?
"""

rows = []
for n, line in enumerate(ITEMS.strip().splitlines(), start=1):
    gold, evidence, text = line.split("|")
    rows.append({"id": f"t{n:02}", "text": text, "evidence": evidence.split(","), "gold": gold})
assert len(rows) == 40 and sum(r["gold"] == "cannot_tell" for r in rows) == 10
path = Path(__file__).resolve().parents[1] / "src" / "doorproof" / "data" / "testset.json"
path.write_text(json.dumps(rows, indent=1) + "\n")
