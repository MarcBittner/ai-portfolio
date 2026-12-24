"""The invented sample: eight stores and the routine that head office wants to release."""

from importlib.resources import files

from .model import Edge, Routine, Scenario, Step, stores_from_csv


def _edge(text: str) -> Edge:
    anchor, minutes = text.split()
    return Edge(anchor=anchor, minutes=int(minutes))


def _step(id, name, start, finish, **kw) -> Step:
    return Step(id=id, name=name, start_from=_edge(start), finish_by=_edge(finish), **kw)


ROUTINE = Routine(
    name="Daily RFID count before opening",
    steps=[
        _step("open_up", "Open up: alarm, tills, safety walk", "open -120", "open 0",
              driver="fixed", fixed_minutes=30, who="lead", protected=True),
        _step("count", "RFID count of the sales floor", "open -180", "open 0",
              driver="floor_units", minutes_per_unit=0.02, who="trained", handheld=True,
              crew_max=3, keep=5),
        _step("fill_am", "Morning fill from the count", "open -180", "open 60",
              driver="sold", minutes_per_unit=0.3, share=0.6, carries=True, crew_max=3,
              after=["count"], keep=8),
        _step("pick_am", "Online orders, first carrier", "open -120", "carrier_am 0",
              driver="orders", minutes_per_unit=4, share=0.6, carries=True, who="trained",
              handheld=True, crew_max=3, after=["count"], protected=True),
        _step("receive", "Receive and unpack the truck", "truck 0", "truck 360",
              driver="cartons", minutes_per_unit=2.5, crew_max=3, protected=True),
        _step("book_in", "Scan the delivery into stock", "truck 0", "close 0",
              driver="cartons", minutes_per_unit=0.6, who="trained", handheld=True,
              crew_max=2, needs=["receive"], days="truck", keep=7),
        _step("fill_pm", "Afternoon fill", "open 180", "close -120",
              driver="sold", minutes_per_unit=0.3, share=0.4, carries=True, crew_max=2,
              after=["book_in"], keep=6),
        _step("pick_pm", "Online orders, last carrier", "carrier_am 0", "carrier_pm 0",
              driver="orders", minutes_per_unit=4, share=0.4, carries=True, who="trained",
              handheld=True, crew_max=3, protected=True),
        _step("high_theft", "High-theft and tag check", "open 60", "close -60",
              driver="fixed", fixed_minutes=45, who="lead", keep=4),
        _step("close_down", "Close: recover the floor, cash, alarm", "close 0", "close 60",
              driver="fixed", fixed_minutes=90, crew_min=2, crew_max=3, protected=True),
    ],
)  # fmt: skip


def sample() -> Scenario:
    text = files(__package__).joinpath("sample_stores.csv").read_text(encoding="utf-8")
    return Scenario(routine=ROUTINE, stores=stores_from_csv(text))
