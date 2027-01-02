"""How each made-up labeler reads each rule: one plain sentence, and the same habit as code keys.

Labelers 1 to 3 label with today's instructions. Labelers 4 to 6 are the three others who
label again after rule 4 is reworded. Written before any scoring code.
"""

SLIP_RATE = 0.03  # any labeler, any message: one of the other labels by mistake

FIRST_THREE = (1, 2, 3)
OTHER_THREE = (4, 5, 6)

# rules 1, 2, 3, 5 and 6 never change
PLAIN = {
    1: "Reads a wish for money back as Money back.",
    2: "Reads a wish for a fix or a new item as Repair or replace.",
    3: "Reads a wish to stop an order or a plan as Cancel.",
    5: "Reads a question about a wish as Just a question.",
    6: "Reads a complaint that asks for nothing as Just a question.",
}
FIXED = {(labeler, rule): text for labeler in FIRST_THREE + OTHER_THREE for rule, text in PLAIN.items()}
# the one habit that is a person's own reading and not the fault of the sentence
FIXED[(2, 6)] = "Reads a complaint as a wish to have it put right, so writes Repair or replace."

# rule 4: labeler, wording -> (sentence, what to do with two or more wishes)
RULE4 = {
    (1, "today"): ("Takes the wish that is asked for first.", {"take": "first"}),
    (2, "today"): ("Takes the wish that is asked for last.", {"take": "last"}),
    (3, "today"): ("Always takes the money if money is one of the wishes, else the first.", {"take": "money"}),
    (4, "a"): ("Takes the wish named first.", {"take": "first"}),
    (5, "a"): ("Takes the wish named first.", {"take": "first"}),
    (6, "a"): ("Takes the wish named first.", {"take": "first"}),
    (4, "b"): ("Follows the rule, but with two wishes still open now and then takes the one named first.",
               {"take": "standing", "open_first": 0.25}),
    (5, "b"): ("Follows the rule, but now and then still counts a wish that was only tried.",
               {"take": "standing", "counts_tried": 0.15}),
    (6, "b"): ("Follows the rule, but with two wishes still open now and then takes the one named last.",
               {"take": "standing", "open_last": 0.15}),
    (4, "c"): ("Writes More than one wish, but sometimes reads a tried wish as no wish any more.",
               {"take": "many", "drops_tried": 0.2}),
    (5, "c"): ("Writes More than one wish, but sometimes reads a tried wish as no wish any more.",
               {"take": "many", "drops_tried": 0.3}),
    (6, "c"): ("Writes More than one wish, but sometimes reads a tried wish as no wish any more.",
               {"take": "many", "drops_tried": 0.15}),
}
