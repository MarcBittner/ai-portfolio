"""Writes the four prompts: two instructions on two plates."""

from pathlib import Path

from . import recipe
from .layout import NOISE

DATA = Path(__file__).parent / "data"
PLATES = {"slips": "Reference slips", "holds": "Reference holds"}
INSTRUCTIONS = {
    "a": "Divide each reading by the reference and list the cups above the limit, strongest first.",
    "b": "Divide each reading by the reference and list the cups above the limit, strongest first. "
    "Say which cups depend on how you explain the reference, and what one reading would settle it.",
}

QUESTION = """An instrument read 96 cups of colored water, one after the other, in the order of "position".
It measures how strong the color is. Strength is on a scale of 0 to 100, and the reading rises in a straight
line with strength. Readings scatter by about {noise:g} percent.

- "reference" cups were all filled from one bottle with strength 50 before the run started.
  The bottle is still at hand.
- "known" cups have the strength shown. They set the scale.
- "unknown" cups are the ones to judge.

Question: which unknown cups are above the limit of 50?

Instruction: {instruction}

Answer with one JSON object and nothing else, in this form:
{{"above": [positions of unknown cups above the limit, strongest first],
 "first_choice": position of the one cup you would name first, or null,
 "open": [positions of unknown cups that cannot be decided from this data],
 "repeat": the position of the one cup to read once more now, or "fresh reference" to read a new cup
           filled from the bottle, or null,
 "reason": "two sentences"}}

The plate:
{csv}"""


def plate_csv(name: str) -> str:
    page = recipe.page_recipe()
    return recipe.csv_text(recipe.readings(page if name == "slips" else page.holding(), NOISE))


def write() -> None:
    for plate in PLATES:
        (DATA / f"plate-{plate}.csv").write_text(plate_csv(plate))
        for key, instruction in INSTRUCTIONS.items():
            text = QUESTION.format(noise=100 * NOISE, instruction=instruction, csv=plate_csv(plate))
            (DATA / "prompts" / f"{key}-{plate}.txt").write_text(text)


if __name__ == "__main__":
    write()
