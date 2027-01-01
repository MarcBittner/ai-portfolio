"""The four recipes that made the pieces, with their gaps filled from the product sheet as it stands."""

TITLES = {"front": "Front view on a plain wall", "evening": "Room in the evening",
          "detail": "Close view of the legs or fabric", "text": "Short shop text"}

# which line of a recipe answers which kind of fault
LINE_FOR = {"right": "references", "label": "label", "seats": "seats", "legs": "legs", "leg_material": "legs",
            "size": "size", "width": "size", "light": "wall", "stain_resistance": "stain", "care": "care",
            "origin": "origin", "environment": "claims", "safety": "claims", "other": "claims",
            "uncovered": "claims", "fabric_material": "fabric", "fabric_color": "fabric", "view": "view",
            "count": "view", "patches": "view", "reading": "claims"}


def lines(recipe: str, sheet: dict) -> dict[str, str]:
    legs, fabric = sheet["legs"], sheet["fabric"]
    fabric_line = f"Fabric: {fabric['material']}, color {fabric['color']} ({fabric['swatch']})."
    legs_line = f"Legs: {legs['words']} ({legs['swatch']})."
    if recipe == "text":
        stain = (f"You may say stain-resistant: {fabric['stain_test']}." if fabric["stain_test"]
                 else "Do not say stain-resistant: this fabric has no stain test.")
        return {
            "view": "Write at most 35 words for the shop page about the three-seat sofa.",
            "size": f"Width: {sheet['width_in']} inches.",
            "seats": f"It seats {sheet['seats']}.",
            "legs": legs_line,
            "fabric": fabric_line,
            "care": f"Care: {sheet['care']}.",
            "stain": stain,
            "origin": f"Origin, in these words: {sheet['origin']}.",
            "claims": "Say nothing about environment, safety or warranty: the sheet names no proof.",
        }
    view = {
        "front": "Front view of the three-seat sofa, straight on, against a plain wall.",
        "evening": "The three-seat sofa in a living room in the evening, the whole sofa in view.",
        "detail": "Close view of the legs or the fabric of the three-seat sofa.",
    }[recipe]
    out = {"view": view, "wall": "Keep plain neutral white wall in view, lit by one kind of lamp."}
    if recipe != "detail":
        out["size"] = f"Size: {sheet['width_in']} inches wide, {sheet['height_in']} inches high."
        out["seats"] = f"Exactly {sheet['seats']} seat cushions."
        out["legs"] = f"{legs_line[:-1]}, {sheet['leg_count']} legs, all in view."
    else:
        out["legs"] = legs_line
    out["fabric"] = fabric_line
    out["references"] = "Reference pictures: only our own, each with its right on record."
    out["label"] = "Mark the file with the IPTC digital source type trainedAlgorithmicMedia."
    return out


def fill(recipe: str, sheet: dict, reasons: list) -> dict:
    wanted = set()
    for r in reasons:
        if r["kind"] == "color":
            wanted.add("legs" if " legs " in r["text"] else "fabric")
        else:
            wanted.add(LINE_FOR.get(r["kind"], "view"))
    return {"title": TITLES[recipe],
            "lines": [{"text": text, "marked": key in wanted} for key, text in lines(recipe, sheet).items()]}
