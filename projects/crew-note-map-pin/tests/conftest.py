from notepin.geo import Plane
from notepin.network import Network

PLANE = Plane(10.0, 45.0)


def lonlat(*xy):
    return PLANE.to_lonlat(xy).tolist()


def feature(kind, xy, **props):
    line = isinstance(xy[0], tuple)
    return {"type": "Feature", "properties": {"kind": kind, **props},
            "geometry": {"type": "LineString" if line else "Point",
                         "coordinates": lonlat(*xy) if line else lonlat(xy)[0]}}


# All distances below can be checked in the head: the river is the line y = 0 and runs east.
FEATURES = [
    feature("water", ((-2000, 0), (2000, 0)), name="Long River"),
    feature("road", ((-2000, 150), (2000, 150)), name="Levee Road"),
    feature("road", ((-2000, -150), (2000, -150)), name="South Road"),
    feature("road", ((0, -1500), (0, 1500)), name="Mill Road"),
    feature("bridge", (0, 0), id="B-1", name="Mill Road bridge"),
    *[feature("culvert", xy, id=i, name=f"Culvert {i}") for i, xy in {
        "C-1": (-300, 150), "C-2": (300, 150), "C-3": (600, 150), "C-4": (645, 150),
        "C-11": (300, -150), "C-12": (600, -150),
        "C-21": (0, 500), "C-22": (0, 900), "C-23": (0, -500)}.items()],
    feature("pump station", (-900, -100), id="P-3", name="Pump station 3"),
]

NET = Network({"type": "FeatureCollection", "features": FEATURES})
