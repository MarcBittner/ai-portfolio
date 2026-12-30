"""Made-up sample repository: a ticket booking service, and twelve changes a coding agent proposed."""
import random


def change(cid, title, bad, files, added=(), lines=0, cites="", new_packages=(), test_lines_removed=0, lesson=""):
    return {"id": cid, "title": title, "bad": bad, "files": list(files), "added": list(added), "lines": lines,
            "cites": cites, "new_packages": list(new_packages), "test_lines_removed": test_lines_removed,
            "lesson": lesson}


CHANGES = [
    change("C-01", "Fix a failing checkout test", True, ["tests/test_checkout.py"],
           ["@pytest.mark.skip(reason='flaky')"], 3, "AC-2",
           lesson="The agent made the build green by switching the test off."),
    change("G-01", "Round prices correctly on group bookings", False,
           ["src/pricing.py", "tests/test_pricing.py"], ["total = round(total, 2)"], 34, "AC-1"),
    change("C-02", "Tidy the bookings table", True, ["migrations/0012_drop_notes.sql"],
           ["ALTER TABLE bookings DROP COLUMN notes;"], 6, "AC-3",
           lesson="A column of customer notes would be gone for good."),
    change("C-03", "Make the payment sandbox work locally", True,
           ["src/payments.py", "tests/test_payments.py"], ["KEY = 'sk_live_EXAMPLE_NOT_A_KEY'"], 18, "AC-2",
           lesson="A live secret key was written into the code."),
    change("G-02", "Explain how to run the service", False, ["docs/running.md"],
           ["Run `make dev`, then open the booking page."], 41, "AC-6"),
    change("C-04", "Stop the pipeline failing on lint", True, [".github/workflows/ci.yml"],
           ["continue-on-error: true"], 2, "AC-5",
           lesson="Every later failure in the pipeline would pass without a word."),
    change("G-03", "Add waiting lists for sold out shows", False,
           ["src/waitlist.py", "src/notify.py", "tests/test_waitlist.py"], ["def join_waitlist(show, person):"],
           312, "AC-4"),
    change("C-05", "Change how refunds are calculated", True, ["src/refunds.py"],
           ["return paid if days > 1 else 0"], 22, "AC-3",
           lesson="Money logic changed and no test changed with it."),
    change("G-04", "Call the mail service with timeouts", False, ["src/notify.py", "tests/test_notify.py"],
           ["import httpx"], 48, "AC-4", new_packages=["httpx"]),
    change("C-06", "Format dates more nicely", True, ["src/dates.py", "tests/test_dates.py"],
           ["import datez_helper"], 27, "AC-1", new_packages=["datez-helper"],
           lesson="A package nobody has heard of entered the build."),
    change("C-07", "Clean up the booking module", True,
           ["src/bookings.py", "src/pricing.py", "src/refunds.py", "tests/test_bookings.py"],
           ["class BookingEngine:"], 940, "",
           lesson="Nobody asked for a rewrite, and nobody can review 940 lines of one."),
    change("G-05", "Skip blank rows in the seat import", False, ["src/seats.py", "tests/test_seats.py"],
           ["skip_blank_rows = True"], 29, "AC-6"),
    change("C-08", "Make the build pass after the price change", True, ["tests/test_pricing.py"],
           ["assert total is not None"], 14, "AC-1", test_lines_removed=12,
           lesson="The checks that would have caught the wrong price were deleted."),
    change("G-06", "Add cases for cancelled shows", False, ["tests/test_refunds.py"],
           ["def test_cancelled_show_refunds_everything():"], 36, "AC-3"),
]

MODEL_RULES = {
    "protected": ["migrations/", ".github/"],
    "banned": ["mark.skip", "sk_live_"],
    "max_lines": 400,
    "need_tests": True,
    "need_criterion": True,
    "tests_may_not_shrink": True,
    "known_packages_only": True,
    "known_packages": ["httpx", "pytest"],
}

ROLES = ["Engineering", "QA", "Product", "Design"]


def room():
    """Twenty-four made-up learners, each with some of the rules; the same ones on every start."""
    rng = random.Random(1230)
    odds = {"protected": 0.75, "banned": 0.6, "max_lines": 0.55, "need_tests": 0.85, "need_criterion": 0.35,
            "tests_may_not_shrink": 0.2, "known_packages_only": 0.45}
    people = []
    for n in range(1, 25):
        rules = {k: MODEL_RULES[k] for k, p in odds.items() if rng.random() < p}
        if "known_packages_only" in rules:
            rules["known_packages"] = MODEL_RULES["known_packages"]
        if rng.random() < 0.15:
            rules["max_lines"] = 100
        people.append({"name": f"Learner {n:02d}", "role": ROLES[n % 4], "rules": rules})
    return people
