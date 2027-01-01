"""The 40 prepared questions and what a right answer has to hold.

`need`: figures that must appear in the answer. `say`: for each group, one of the phrases must appear.
"""

from dataclasses import dataclass

KINDS = {"lookup": "read one figure", "sum": "work out a figure", "why": "find a reason",
         "both": "a figure first, then its reason"}


@dataclass(frozen=True)
class Question:
    id: str
    company: str
    kind: str
    text: str
    need: tuple[float, ...] = ()
    say: tuple[tuple[str, ...], ...] = ()


def q(number, company, kind, text, need=(), say=()):
    return Question(f"q{number}", company, kind, text, tuple(need), tuple(tuple(group) for group in say))


V, O, L = "veltrane", "oskerry", "lumbrick"

QUESTIONS = [
    q(1, V, "both", "Which Veltrane Pumps product line lost the most revenue in 2025, and why?",
      [33.5], [["valve"], ["fire"]]),
    q(2, V, "lookup", "What was Veltrane Pumps' total revenue in 2025?", [801.4]),
    q(3, V, "sum", "By what percent did Veltrane Pumps' service contract revenue grow in 2025?", [23.7]),
    q(4, V, "why", "Why did Veltrane Pumps take on more debt?", [], [["casting line"]]),
    q(5, V, "sum", "What was Veltrane Pumps' gross margin in 2025, in percent of total revenue?", [33.5]),
    q(6, V, "both", "Did Veltrane Pumps' cash go up or down in 2025, by how much, and why?",
      [16.3], [["stock", "inventory"], ["fire"]]),
    q(7, V, "lookup", "How much did Veltrane Pumps spend on capital in 2025?", [57.4]),
    q(8, V, "sum", "By how much did Veltrane Pumps' operating income fall in 2025?", [11.6]),
    q(9, V, "why", "Is the insurance claim for the fire at Veltrane Pumps booked?", [],
      [["not yet agreed", "not been agreed", "not agreed", "no amount", "not booked", "not yet booked"]]),
    q(10, V, "both", "Which Veltrane Pumps revenue line grew fastest in percent, and what drove it?",
      [23.7], [["service"], ["yearly plan", "annual plan"]]),
    q(11, V, "both", "What is the biggest single-customer risk in Veltrane Pumps' largest product line by "
      "revenue?", [], [["fifth", "20%", "20 percent"], ["city", "water programme"]]),
    q(12, V, "sum", "What was Veltrane Pumps' total debt minus cash at the end of 2025?", [157.8]),
    q(13, V, "why", "What held down Veltrane Pumps' gross profit?", [], [["steel", "casting"]]),
    q(14, O, "both", "Which Oskerry Foods product line shrank the most in 2025, and why?",
      [], [["frozen"], ["own label", "own-label", "private label"]]),
    q(15, O, "lookup", "What was Oskerry Foods' net income in 2025?", [36.7]),
    q(16, O, "sum", "By what percent did Oskerry Foods' baked snack revenue grow in 2025?", [16.9]),
    q(17, O, "why", "Why did Oskerry Foods' debt go down?", [], [["cold store"]]),
    q(18, O, "sum", "What was Oskerry Foods' operating margin in 2025, in percent of total revenue?", [6.3]),
    q(19, O, "both", "Oskerry Foods sold more in 2025 but earned less gross profit. By how much did gross profit "
      "fall, and why?", [16.8], [["potato", "harvest"], ["energy"]]),
    q(20, O, "lookup", "How much cash did Oskerry Foods hold at the end of 2025?", [72.4]),
    q(21, O, "both", "Which Oskerry Foods product line grew in 2025, by how much, and what caused it?",
      [51.5], [["snack"], ["cracker", "acquisition", "purchase", "acquired", "bought"]]),
    q(22, O, "why", "What did the product recall cost Oskerry Foods and where was it booked?",
      [4.2], [["operating expense"]]),
    q(23, O, "sum", "By how much did Oskerry Foods' capital spending fall in 2025?", [12.4]),
    q(24, O, "both", "When does the agreement end with the customer behind Oskerry Foods' falling sales?",
      [], [["june 2027"]]),
    q(25, O, "why", "Why did Oskerry Foods' operating expenses fall?", [], [["harlow vale", "sales office"]]),
    q(26, O, "sum", "What share of Oskerry Foods' 2025 revenue came from frozen meals, in percent?", [50.3]),
    q(27, O, "why", "What brought Oskerry Foods' cash up?", [], [["stock", "inventory"]]),
    q(28, L, "both", "Which Lumbrick Software revenue line fell the most in 2025, and why?",
      [31.4], [["licen"], ["no longer sold", "no longer being sold", "stopped selling", "stopped being sold", "ceased", "no new licen"]]),
    q(29, L, "lookup", "What was Lumbrick Software's operating income in 2025?", [7.4]),
    q(30, L, "sum", "By what percent did Lumbrick Software's subscription revenue grow in 2025?", [29.8]),
    q(31, L, "why", "Why did Lumbrick Software's cash rise?", [], [["in advance", "upfront", "up front"]]),
    q(32, L, "sum", "How much did Lumbrick Software's net income improve from 2024 to 2025?", [19.3]),
    q(33, L, "both", "Lumbrick Software's gross margin changed in 2025. What was it in 2025 in percent, and what "
      "helped it?", [72.0], [["hosting", "data centre", "data center"]]),
    q(34, L, "lookup", "How much consulting revenue did Lumbrick Software report for 2025?", [39.8]),
    q(35, L, "why", "What did the August security incident cost Lumbrick Software?", [1.8], [["credit"]]),
    q(36, L, "both", "What risk remains for Lumbrick Software from the revenue line that shrank most?",
      [], [["9 percent", "9%"], ["not yet agreed", "not agreed", "have not", "yet to", "not moved"]]),
    q(37, L, "why", "When does Lumbrick Software's loan fall due?", [], [["2027"]]),
    q(38, L, "sum", "By how much did Lumbrick Software's operating expenses rise in 2025?", [3.5]),
    q(39, V, "lookup", "What was Veltrane Pumps' net income in 2025?", [49.8]),
    q(40, L, "both", "Lumbrick Software turned an operating profit. How large was it, and what kept costs in check?",
      [7.4], [["hiring", "freeze", "frozen"]]),
]

BY_ID = {question.id: question for question in QUESTIONS}
