"""An invented fleet. Port names are real, so the seasons make sense; each reading and each ship is made up."""
from .model import Costs, Port, Reading, Ship, Stay

PORTS = [
    Port(name="Singapore", mean_temp=29, swing=1, warmest=6, food=0),
    Port(name="Santos", mean_temp=24, swing=3, warmest=2, food=1),
    Port(name="Rotterdam", mean_temp=12, swing=7, warmest=8, food=1, limit="low"),
    Port(name="Algeciras", mean_temp=18, swing=4, warmest=8, food=0),
    Port(name="Jebel Ali", mean_temp=27, swing=6, warmest=8, food=0),
    Port(name="Houston", mean_temp=23, swing=7, warmest=8, food=1),
    Port(name="Busan", mean_temp=17, swing=6, warmest=8, food=0),
    Port(name="Durban", mean_temp=23, swing=3, warmest=2, food=0),
    Port(name="Tema", mean_temp=27, swing=2, warmest=4, food=1),
    Port(name="Valparaiso", mean_temp=15, swing=2, warmest=2, food=1),
]
SHIPS = [
    Ship(name="Aster", fuel=45, budget=26, slime=4, month=3, stays=[
        Stay(port="Tema", days=5, sea=12), Stay(port="Algeciras", days=3, sea=5), Stay(port="Rotterdam", days=4, sea=10)]),
    Ship(name="Borealis", fuel=60, budget=40, slime=6, month=3, stays=[
        Stay(port="Durban", days=4, sea=11), Stay(port="Santos", days=8, sea=9), Stay(port="Tema", days=4, sea=8),
        Stay(port="Algeciras", days=3, sea=4)]),
    Ship(name="Cygnus", fuel=52, budget=28, slime=5, month=3, stays=[
        Stay(port="Singapore", days=7, sea=9), Stay(port="Jebel Ali", days=7, sea=12), Stay(port="Durban", days=5, sea=14)]),
]


def r(n, ship, port, month, days, slime, source="sensor"):
    return Reading(id=f"R{n}", ship=ship, port=port, month=month, days=days, slime=slime, source=source)


READINGS = [
    r(1, "Aster", "Rotterdam", 11, 4, 9), r(2, "Cygnus", "Singapore", 11, 6, 43), r(3, "Dorado", "Singapore", 12, 5, 35),
    r(4, "Borealis", "Algeciras", 12, 3, 11), r(5, "Cygnus", "Jebel Ali", 12, 7, 30), r(6, "Aster", "Tema", 12, 5, 41),
    r(7, "Dorado", "Busan", 12, 4, 10), r(8, "Borealis", "Durban", 1, 4, 24), r(9, "Cygnus", "Singapore", 1, 6, 39),
    r(10, "Aster", "Algeciras", 1, 4, 13), r(11, "Dorado", "Singapore", 2, 7, 46), r(12, "Aster", "Tema", 2, 6, 47),
    r(13, "Cygnus", "Jebel Ali", 2, 6, 27), r(14, "Dorado", "Singapore", 2, 5, 33),
]
NEXT = [
    r(15, "Aster", "Santos", 3, 6, 64),
    r(16, "Dorado", "Singapore", 3, 7, 97),
    r(17, "Dorado", "Singapore", 3, 7, 44, "diver"),
]
REPORT = ("Diver inspection, Dorado at Singapore, after 7 days alongside. Untreated test patch: about 44% covered in slime. "
          "The sensor window itself is coated.")


def sample() -> dict:
    return {"ports": PORTS, "ships": SHIPS, "costs": Costs(), "readings": READINGS, "next": NEXT, "report": REPORT}
