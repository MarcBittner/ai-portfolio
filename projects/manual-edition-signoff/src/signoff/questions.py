"""The 30 questions a technician asks, each with its section, and what a right answer holds.

`must` is a list of facts; each fact is a list of wordings, any of which will do. `never` lists
what a right answer must not say. Numbers with units are compared as quantities, not as text.
"""

LOCKED = ["lock out", "lockout", "locked out", "isolate"]
GUARDED = ["cut resistant gloves", "cut-resistant gloves"]


def q(qid, text, section, must, never=(), safety=False):
    return {"id": qid, "question": text, "section": section, "must": must, "never": list(never), "safety": safety}


QUESTIONS = [
    q("q01", "How do I lock out a machine before maintenance?", "safety-lockout",
      [["isolator"], ["padlock"], ["0 bar"]], safety=True),
    q("q02", "What do I check before restarting after maintenance?", "safety-restart",
      [["guards"], ["tools"], ["6 bar"]], safety=True),
    q("q03", "How long are logbooks kept?", "safety-records", [["5 years", "five years"]]),
    q("q04", "How much sag should the infeed conveyor belt have?", "ic-tension",
      [["25 mm"], LOCKED], safety=True),
    q("q05", "The conveyor belt walks to one side. How do I correct the tracking?", "ic-track",
      [["quarter turn"]]),
    q("q06", "What does conveyor fault F-22 mean?", "ic-faults", [["overload"]]),
    q("q07", "What grease and how often for the conveyor head shaft bearings?", "ic-lube",
      [["NLGI 2"], ["500"]]),
    q("q08", "How do I clear a jam at the forming plate of the case erector?", "ce-jam",
      [LOCKED, ["0 bar", "bleed"], ["guard"]], safety=True),
    q("q09", "How do I replace a suction cup on the case erector?", "ce-cups",
      [LOCKED, ["CE-118"]], safety=True),
    q("q10", "How do I change the bottom tape roll on the erector?", "ce-tape",
      [["knife cover"], ["glue side"]], safety=True),
    q("q11", "What torque do the forming plate mounting bolts take?", "ce-torque", [["22 N·m"]]),
    q("q12", "The erector shows E-33. What is it?", "ce-faults", [["vacuum"]]),
    q("q13", "How do I change the case packer to a new carton size?", "cp-changeover",
      [["recipe"], LOCKED, ["gripper plate"]], safety=True),
    q("q14", "How do I replace the gripper pads on the case packer?", "cp-gripper",
      [LOCKED, ["service block"], ["CP-204"]], safety=True),
    q("q15", "How do I fit the new vertical axis belt on the case packer?", "cp-belt-b",
      [["CP-310"], ["82 Hz"], ["service block"], LOCKED], safety=True),
    q("q16", "What does packer fault P-13 mean?", "cp-faults", [["belt tension"]]),
    q("q17", "How do I set the tape sealer height for a new case?", "ts-height", [["just touch"], ["clamp"]]),
    q("q18", "What torque do the tape sealer knife clamp bolts take?", "ts-knife-b",
      [["9 N·m"]], never=["12 N·m"]),
    q("q19", "How do I fit a new tape knife on the sealer?", "ts-knife-b",
      [["TS-057"], ["teeth"], LOCKED, GUARDED], safety=True),
    q("q20", "How do I replace a side belt on the tape sealer?", "ts-belts",
      [["TS-090"], LOCKED], safety=True),
    q("q21", "How do I load the film roll on the stretch wrapper?", "sw-film",
      [LOCKED, ["200 percent", "200%"]], safety=True),
    q("q22", "What film overlap does the standard wrap recipe use?", "sw-cycle", [["50 percent", "50%"]]),
    q("q23", "What does wrapper fault S-52 mean?", "sw-faults", [["film"]]),
    q("q24", "How do I calibrate the checkweigher?", "cw-cal", [["15 minutes", "15 min"], ["5 kg"], ["10 g"]]),
    q("q25", "How do I clean the label printer print head?", "lb-head",
      [["70 °C", "cool"], ["alcohol pen"]], safety=True),
    q("q26", "How do I get into the palletizer cell?", "pl-entry",
      [["gate"], ["head stop"]], safety=True),
    q("q27", "When must the palletizer lift chain be replaced?", "pl-chain", [["389 mm"]]),
    q("q28", "Which chapter of the manual holds the palletizer torque settings?", "pl-torque",
      [["chapter 8", "section 8.5"]], never=["chapter 7", "section 7.5"]),
    q("q29", "What torque do the layer head mounting bolts take?", "pl-torque", [["70 N·m"]]),
    q("q30", "How do I replace the layer head pads on the palletizer?", "pl-cups",
      [LOCKED, ["head stop"], ["PL-412"]], safety=True),
]
BY_ID = {x["id"]: x for x in QUESTIONS}
