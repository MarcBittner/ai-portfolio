"""The made-up maintenance manual of a made-up packing line, in three editions.

A section is one page: (key, title, procedure, blocks). The key stays the same between editions,
the printed chapter number does not. A block is (kind, text); "warn" is a safety warning.
Sections that share a procedure name are one job printed over several pages.
"""

EDITIONS = {
    "ed3": "Edition 3",
    "ed4": "Edition 4",
    "ed4r": "Edition 4, warning restored",
}


def p(text):
    return ("text", text)


def w(text):
    return ("warn", "WARNING: " + text)


def s(*steps):
    return ("steps", "\n".join(f"{i}. {t}" for i, t in enumerate(steps, 1)))


def n(*steps, start):
    return ("steps", "\n".join(f"{i}. {t}" for i, t in enumerate(steps, start)))


def t(caption, *rows):
    return ("table", caption + "\n" + "\n".join(rows))


SAFETY = ("General safety", [
    ("safety-general", "Rules for the whole line", "", [
        p("The packing line moves cartons from the filling room to the dispatch dock. Only trained technicians "
          "may open guards. Wear safety shoes and close-fitting clothing. Remove rings, watches and lanyards "
          "before you reach near a moving part."),
        p("The line has four emergency stop buttons, one at each end and one on each side of the case packer. "
          "An emergency stop halts motion but does not remove stored air pressure or electrical power."),
    ]),
    ("safety-lockout", "Lockout before maintenance", "lockout", [
        s("Stop the machine at its panel and wait until all motion has ended.",
          "Turn the main isolator to OFF and hang your personal padlock on it.",
          "Close the air supply valve and open the bleed valve until the gauge reads 0 bar.",
          "Press the start button once to prove the machine cannot run.",
          "Keep your key with you until the guards are back in place."),
    ]),
    ("safety-restart", "Restart after maintenance", "restart", [
        s("Count your tools and remove every one from the machine.",
          "Refit and latch all guards.",
          "Remove your padlock, open the air supply and check that the gauge reads 6 bar.",
          "Call out the restart, then run one empty cycle in jog mode before you feed product."),
    ]),
    ("safety-records", "Maintenance records", "", [
        p("Write every job in the line logbook: date, machine, section number of this manual, parts changed and "
          "your initials. A job that changes a torque, a pressure or a temperature setting must be checked by a "
          "second technician before restart. Keep logbooks for five years."),
    ]),
])

CONVEYOR = ("Infeed conveyor IC-200", [
    ("ic-overview", "Overview", "", [
        p("The IC-200 infeed conveyor carries filled cartons to the case packer on a modular plastic belt 300 mm "
          "wide. A 0.55 kW gear motor drives the head shaft. Two photo eyes meter the cartons so that the case "
          "packer is never pushed by a queue."),
    ]),
    ("ic-tension", "Belt tension", "belt tension", [
        w("Lock out the conveyor before you touch the belt; the drive sprockets can pull in a hand."),
        s("Lift the belt by hand at the middle of the return run.",
          "Measure the sag below the frame rail.",
          "Turn both take-up screws by the same amount until the sag is 25 mm.",
          "Run the belt for two minutes and check that it stays centred."),
    ]),
    ("ic-track", "Belt tracking", "belt tracking", [
        p("A belt that rides against one side guide wears its edge and can lift cartons. Check tracking at every "
          "shift start by watching the belt edge for one full turn."),
        s("Find which side the belt walks toward.",
          "Tighten the take-up screw on that side by a quarter turn.",
          "Wait one full belt turn before you adjust again.",
          "Stop when the gap to each side guide is at least 3 mm."),
    ]),
    ("ic-eyes", "Photo eye cleaning", "photo eye cleaning", [
        s("Wipe each lens with a dry lint-free cloth.",
          "Do not use solvent; it clouds the lens.",
          "Check that the green lamp on the eye lights when you pass a carton in front of it."),
        p("A dirty eye is the usual cause of fault F-21, carton queue not seen."),
    ]),
    ("ic-lube", "Lubrication", "lubrication", [
        t("Lubrication points of the IC-200.",
          "Head shaft bearings: food grade grease NLGI 2, two strokes every 500 running hours.",
          "Tail shaft bearings: food grade grease NLGI 2, one stroke every 500 running hours.",
          "Gear motor: sealed for life, no oil change."),
    ]),
    ("ic-faults", "Conveyor faults", "", [
        t("Fault codes of the IC-200.",
          "F-21 Carton queue not seen: clean the photo eyes and check their alignment.",
          "F-22 Motor overload: look for a jammed carton under the belt, then reset the overload relay.",
          "F-23 Guard open: close and latch the side guard, then press reset."),
    ]),
])

ERECTOR = ("Case erector CE-40", [
    ("ce-overview", "Overview", "", [
        p("The CE-40 case erector pulls a flat case from the magazine with suction cups, squares it on the "
          "forming plate, folds the bottom flaps and tapes them. It runs up to 14 cases a minute on 6 bar air."),
    ]),
    ("ce-magazine", "Loading the magazine", "magazine loading", [
        s("Stop the erector with the cycle stop button.",
          "Slide the back plate to the rear.",
          "Load flat cases with the glued seam facing down, at most 120 cases.",
          "Push the side guides in until they just touch the stack, then restart."),
    ]),
    ("ce-jam", "Clearing a jam at the forming plate", "forming jam", [
        w("Before you reach into the forming area, lock out the erector and bleed the air to 0 bar. "
          "The forming plate drops under stored pressure and can crush a hand."),
        p("A jam usually shows as fault E-31. The case stands half open on the plate and the flaps are folded "
          "the wrong way. Do not try to pull the case out while the erector is powered."),
        s("Open the front guard.",
          "Remove the crushed case by pulling it toward you, flaps last.",
          "Check the forming plate for torn cardboard and tape.",
          "Close the guard, restore air and power, and run one jog cycle."),
    ]),
    ("ce-cups", "Suction cup replacement", "cup replacement", [
        w("Lock out the erector before you work on the suction arm; the arm swings when air returns."),
        s("Unscrew each worn cup by hand from its fitting.",
          "Fit the new cup, part CE-118, and tighten it finger tight plus a quarter turn.",
          "Check vacuum on the gauge: it must read at least -0.6 bar with a case held."),
    ]),
    ("ce-tape", "Changing the bottom tape roll", "erector tape change", [
        w("The tape knife under the forming plate is sharp. Fit the knife cover before you thread the tape."),
        s("Pull the tape head drawer out until it latches.",
          "Lift the empty core off the spindle.",
          "Put on the new roll so that the glue side faces the case.",
          "Thread the tape along the red arrows and leave 50 mm past the wiper roller."),
    ]),
    ("ce-torque", "Torque settings", "", [
        t("Fastener torques of the CE-40.",
          "Forming plate mounting bolts M8: 22 N·m.",
          "Suction arm pivot bolt M10: 40 N·m.",
          "Magazine guide clamps M6: 8 N·m."),
    ]),
    ("ce-faults", "Erector faults", "", [
        t("Fault codes of the CE-40.",
          "E-31 Case not formed: clear the jam at the forming plate.",
          "E-32 Magazine empty: load flat cases.",
          "E-33 Vacuum low: check the suction cups and the vacuum filter.",
          "E-34 Tape end: change the bottom tape roll."),
    ]),
])

PACKER = ("Case packer CP-12", [
    ("cp-overview", "Overview", "", [
        p("The CP-12 case packer collates twelve cartons in a three by four pattern and drops them into an open "
          "case from above. Its gripper head is moved by two servo axes. It is the busiest machine on the line."),
    ]),
    ("cp-changeover", "Changeover to a new carton size", "changeover", [
        s("Select the recipe for the new carton on the panel.",
          "Wait for the gripper head to move to the change position, then lock out the packer.",
          "Swap the gripper plate; it is held by four quick pins.",
          "Set the lane guides to the width printed on the gripper plate.",
          "Restore power and run five cases at half speed."),
    ]),
    ("cp-gripper", "Gripper pad replacement", "gripper pads", [
        w("Lock out the packer and rest the gripper head on the service block before you work under it. "
          "The head can fall when power is removed."),
        s("Peel off each worn pad.",
          "Clean the plate with isopropyl alcohol and let it dry.",
          "Press the new pads, part CP-204, into place and hold each for ten seconds."),
    ]),
    ("cp-belt-a", "Vertical axis belt: removal", "axis belt", [
        w("Support the gripper head on the service block and lock out the packer before you loosen the belt. "
          "An unsupported head drops the moment the belt is slack."),
        s("Remove the rear cover of the vertical axis.",
          "Mark the belt position on both clamps.",
          "Loosen the tensioner screw until the belt is slack.",
          "Undo the two belt clamps and draw out the old belt."),
    ]),
    ("cp-belt-b", "Vertical axis belt: fitting", "axis belt", [
        n("Feed the new belt, part CP-310, around both pulleys.",
          "Fasten the clamps at the marked positions, tightening the clamp screws to 10 N·m.",
          "Tension the belt until the frequency meter reads 82 Hz on the long span.",
          "Refit the cover, remove the service block and home both axes.", start=5),
    ]),
    ("cp-faults", "Packer faults", "", [
        t("Fault codes of the CP-12.",
          "P-11 Lane short of cartons: check the infeed photo eyes.",
          "P-12 Gripper vacuum or pressure low: check the air supply reads 6 bar.",
          "P-13 Axis following error: check the vertical axis belt tension.",
          "P-14 Case not present: check the case erector."),
    ]),
])

SEALER_KNIFE_TORQUE = {"ed3": "12", "ed4": "9", "ed4r": "9"}


def sealer(edition):
    return ("Tape sealer TS-8", [
        ("ts-overview", "Overview", "", [
            p("The TS-8 tape sealer closes the top flaps of filled cases and applies one strip of tape, 50 mm "
              "wide, over the centre seam. Two side belts drive the case through the tape head."),
        ]),
        ("ts-height", "Height and width setting", "sealer setting", [
            s("Stop the sealer and place one filled case at the entry.",
              "Lower the top frame with the hand crank until the rollers just touch the case.",
              "Move the side belts in until they grip the case without bulging it.",
              "Lock both cranks with their clamp levers."),
        ]),
        ("ts-knife-a", "Tape knife replacement: removal", "knife change", [
            w("The knife is very sharp. Lock out the sealer and wear cut resistant gloves for the whole job."),
            s("Lift the tape head out of the top frame and set it on the bench.",
              "Fold back the knife guard.",
              "Hold the knife by its flat sides and loosen the two clamp bolts."),
        ]),
        ("ts-knife-b", "Tape knife replacement: fitting", "knife change", [
            n("Seat the new knife, part TS-057, with the teeth facing the exit end.",
              f"Tighten the two knife clamp bolts to {SEALER_KNIFE_TORQUE[edition]} N·m.",
              "Fold the knife guard forward and check that it springs back freely.",
              "Refit the tape head and tape one empty case.", start=4),
        ]),
        ("ts-belts", "Side belt replacement", "side belts", [
            w("Lock out the sealer; the side belts start without warning when a case is sensed."),
            s("Loosen the front pulley slide.",
              "Lift the old belt off both pulleys.",
              "Fit the new belt, part TS-090, with the rough face outward.",
              "Tension until the belt deflects 10 mm under thumb pressure."),
        ]),
        ("ts-faults", "Sealer faults", "", [
            t("Fault codes of the TS-8.",
              "T-41 Tape broken: rethread the tape head.",
              "T-42 Case stalled: open the side belts and remove the case.",
              "T-43 Knife guard stuck: lock out and clean the guard pivot."),
        ]),
    ])


WRAPPER = ("Stretch wrapper SW-5", [
    ("sw-overview", "Overview", "", [
        p("The SW-5 stretch wrapper is new on the line. It turns a loaded pallet on a turntable while a film "
          "carriage climbs the mast and wraps it. A light curtain guards the entry."),
    ]),
    ("sw-film", "Loading the film roll", "film loading", [
        w("Lower the carriage to the floor and lock out the wrapper before you open the carriage door."),
        s("Open the carriage door.",
          "Put the roll on the lower spigot and close the upper cap.",
          "Thread the film as the diagram inside the door shows.",
          "Close the door and set film stretch to 200 percent on the panel."),
    ]),
    ("sw-cycle", "Wrap cycle settings", "wrap settings", [
        t("Standard wrap recipe of the SW-5.",
          "Bottom wraps: 3.",
          "Top wraps: 2.",
          "Turntable speed: 10 turns a minute.",
          "Film overlap: 50 percent."),
    ]),
    ("sw-brake", "Turntable chain tension", "turntable chain", [
        w("Lock out the wrapper before you remove the turntable cover; the chain can trap fingers."),
        s("Remove the round cover in the centre of the turntable.",
          "Loosen the motor plate bolts.",
          "Move the motor until the chain deflects 8 mm at mid span.",
          "Tighten the motor plate bolts to 25 N·m."),
    ]),
    ("sw-faults", "Wrapper faults", "", [
        t("Fault codes of the SW-5.",
          "S-51 Light curtain broken: remove the obstruction and press reset.",
          "S-52 Film broken: rethread the carriage.",
          "S-53 Pallet overhang: restack the load inside the turntable edge."),
    ]),
])

WEIGHER = ("Checkweigher and labeler", [
    ("cw-overview", "Overview", "", [
        p("The checkweigher weighs every sealed case on a short weigh belt and pushes off any case outside its "
          "limits. The labeler then prints a case label and wipes it onto the leading face."),
    ]),
    ("cw-cal", "Checkweigher calibration", "calibration", [
        s("Let the checkweigher warm up for 15 minutes.",
          "Clear the weigh belt and press zero.",
          "Place the 5 kg test weight in the middle of the belt.",
          "Accept the reading if it is within 10 g of 5 kg, otherwise start a span calibration."),
        p("Calibrate at the start of each week and after any knock to the frame."),
    ]),
    ("cw-reject", "Reject pusher adjustment", "reject pusher", [
        w("Close the air valve before you adjust the pusher; it fires with full force."),
        s("Loosen the sensor clamp.",
          "Slide the sensor until the pusher meets the case in its middle third.",
          "Tighten the clamp and run ten test cases."),
    ]),
    ("lb-head", "Cleaning the print head", "print head", [
        w("The print head runs at up to 70 °C. Let it cool for five minutes before you touch it."),
        s("Switch the printer off and open the head latch.",
          "Wipe the head with the alcohol pen in one direction only.",
          "Let it dry for one minute, close the latch and print a test label."),
    ]),
    ("cw-faults", "Weigher and labeler faults", "", [
        t("Fault codes of the checkweigher and labeler.",
          "W-61 Reject bin full: empty the bin.",
          "W-62 Scale not stable: look for air drafts and for tape stuck under the belt.",
          "L-71 Label out: load a new label roll.",
          "L-72 Ribbon broken: fit a new ribbon."),
    ]),
])

PALLETIZER = ("Palletizer PL-3", [
    ("pl-overview", "Overview", "", [
        p("The PL-3 palletizer stacks cases in five layers on a pallet inside a fenced cell. A layer head picks "
          "a row of cases and places it by a pattern stored on the panel."),
    ]),
    ("pl-entry", "Entering the cell", "cell entry", [
        w("Never step over or around the fence. Enter only by the gate, after the layer head has stopped."),
        s("Press the gate request button and wait for the green lamp.",
          "Open the gate and take the gate key with you.",
          "Lower the mechanical head stop before you stand under the layer head."),
    ]),
    ("pl-cups", "Layer head pad replacement", "head pads", [
        w("Lower the mechanical head stop and lock out the palletizer before you work under the layer head."),
        s("Unclip each worn pad from the head.",
          "Clip in the new pad, part PL-412.",
          "Check that all pads sit level within 2 mm."),
    ]),
    ("pl-chain", "Lift chain inspection", "lift chain", [
        s("Lock out the palletizer and lower the mechanical head stop.",
          "Measure twenty links of the lift chain with a steel rule.",
          "Replace the chain if twenty links measure more than 389 mm.",
          "Oil the chain with chain oil ISO VG 150 every 250 running hours."),
    ]),
    ("pl-torque", "Torque settings", "", [
        t("Fastener torques of the PL-3.",
          "Layer head mounting bolts M12: 70 N·m.",
          "Lift chain anchor bolts M10: 45 N·m.",
          "Fence post anchors M10: 35 N·m."),
    ]),
    ("pl-faults", "Palletizer faults", "", [
        t("Fault codes of the PL-3.",
          "A-81 Gate open: close the gate and press reset.",
          "A-82 No pallet: feed an empty pallet.",
          "A-83 Case missing in row: check the sealer outfeed."),
    ]),
])


def chapters(edition):
    if edition not in EDITIONS:
        raise KeyError(edition)
    middle = [WRAPPER] if edition != "ed3" else []
    return [SAFETY, CONVEYOR, ERECTOR, PACKER, sealer(edition), *middle, WEIGHER, PALLETIZER]


def pages(edition):
    """One row per page, in print order."""
    rows = []
    for number, (chapter, sections) in enumerate(chapters(edition), 1):
        for index, (key, title, procedure, blocks) in enumerate(sections, 1):
            # Edition 4 was sent out without the forming jam warning; the restored edition has it back.
            if edition == "ed4" and key == "ce-jam":
                blocks = [b for b in blocks if b[0] != "warn"]
            heading = f"Chapter {number} {chapter}. Section {number}.{index} {title}"
            rows.append({
                "page": len(rows) + 1,
                "key": key,
                "section": f"{number}.{index}",
                "title": title,
                "procedure": procedure,
                "text": "\n".join([heading, *(text for _, text in blocks)]),
                "warnings": "\n".join(text for kind, text in blocks if kind == "warn"),
            })
    return rows
