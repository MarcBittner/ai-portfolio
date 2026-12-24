"""Invented records for three source systems: last night's catalog, and what each source holds tonight."""

import copy

LAST_NIGHT, TONIGHT = "2031-05-13", "2031-05-14"

SOURCES = {
    "earth": ("Earth observation archive", "REST API, 20 records a page"),
    "planetary": ("Planetary science archive", "S3-style drop with a manifest"),
    "challenges": ("Public challenge projects", "Database connector"),
}


def record(key, title, about, *, office, theme, period, area, doi=None, access="public", modified="2031-04-02",
           file=None, media="application/x-netcdf"):
    slug = "-".join("".join(c if c.isalnum() else " " for c in title.lower()).split())
    out = {
        "identifier": key, "title": title, "description": about, "keyword": theme, "modified": modified,
        "publisher": {"name": office},
        "contactPoint": {"fn": f"{office} data desk", "hasEmail": f"mailto:{theme[0]}@data.example.org"},
        "accessLevel": access, "bureauCode": ["900:00"], "programCode": ["900:001"],
        "license": "https://creativecommons.org/publicdomain/zero/1.0/", "temporal": period, "spatial": area,
        "distribution": [{"downloadURL": f"https://files.example.org/{file or slug + '.nc'}", "mediaType": media}],
    }
    if doi:
        out["landingPage"] = f"https://doi.org/{doi}"
    if access != "public":
        out["rights"] = "Held back until the review is finished."
    return out


def _earth():
    subjects = [
        ("Sea surface temperature", "ocean"), ("Sea ice extent", "ice"), ("Ocean colour", "ocean"),
        ("Sea level height", "ocean"), ("Soil moisture", "land"), ("Vegetation greenness", "land"),
        ("Snow cover", "ice"), ("Land surface temperature", "land"), ("Aerosol depth", "air"),
        ("Total column ozone", "air"), ("Nitrogen dioxide column", "air"), ("Methane column", "air"),
        ("Cloud fraction", "air"), ("Precipitation rate", "air"), ("Water vapour", "air"),
        ("Active fire detections", "land"), ("Night light intensity", "land"), ("Glacier velocity", "ice"),
        ("Groundwater storage change", "land"), ("Leaf area index", "land"), ("Surface albedo", "land"),
        ("Wind speed over ocean", "ocean"), ("Ocean salinity", "ocean"), ("Lake water level", "land"),
    ]
    products = [("daily grid", "2002-01-01"), ("eight day composite", "2002-01-01"), ("monthly mean", "2000-03-01"),
                ("orbit swath", "2011-06-01")]
    live = []
    for subject, theme in subjects:
        for product, start in products:
            n = len(live) + 1
            live.append(record(
                f"EO-{n:04}", f"{subject}, {product}", f"{subject} from orbit, delivered as a {product}.",
                office="Earth observation office", theme=[theme, "satellite"], period=f"{start}/2031-03-31",
                area="Global", doi=f"10.5555/eo.{n:04}"))
    now = copy.deepcopy(live)
    now[6]["temporal"] = "2000-03-01/2031-04-30"
    now[6]["modified"] = "2031-05-13"
    now[22]["description"] += " Recalibrated against ship readings."
    now[22]["modified"] = "2031-05-13"
    now[40]["keyword"] = ["air", "satellite", "air quality"]
    now[40]["modified"] = "2031-05-12"
    del now[87]["contactPoint"]["hasEmail"]
    now[87]["modified"] = "2031-05-13"
    for subject, n in (("Permafrost thaw depth", 97), ("Coastal chlorophyll", 98)):
        now.append(record(
            f"EO-{n:04}", f"{subject}, monthly mean", f"{subject} from orbit, delivered as a monthly mean.",
            office="Earth observation office", theme=["land", "satellite"], period="2028-01-01/2031-04-30",
            area="Global", doi=f"10.5555/eo.{n:04}", modified="2031-05-13"))
    now = [r for r in now if r["identifier"] not in ("EO-0050", "EO-0077")]
    return live, now


def _planetary():
    bodies = ["Mars", "Moon", "Mercury", "Europa"]
    subjects = ["Surface mosaic", "Topography grid", "Thermal inertia map", "Gravity field model", "Crater catalogue",
                "Mineral abundance map", "Magnetic field readings", "Slope and roughness map", "Radar echo profiles",
                "Reflectance spectra", "Shadow and lighting model"]
    live = []
    for body in bodies:
        for subject in subjects:
            n = len(live) + 1
            live.append(record(
                f"urn:planetary:{n:04}", f"{subject} of {body}", f"{subject} of {body}, compiled from orbiter data.",
                office="Planetary science office", theme=["planetary", body.lower()], period="2009-07-01/2030-12-31",
                area=body, doi=f"10.5555/pa.{n:04}"))
    extra = {"office": "Planetary science office", "theme": ["planetary", "mars"],
             "period": "2018-05-01/2030-12-31", "area": "Mars"}
    live += [
        record("urn:planetary:0045", "Dust storm atlas", "Every regional dust storm, with outlines.", **extra),
        record("urn:planetary:0046", "Crater rim elevation profiles", "Profiles across 412 crater rims.",
               file="rim-profiles.csv", media="text/csv", **extra),
        record("urn:planetary:0047", "Landing site hazard survey", "Slopes and boulders at candidate landing sites.",
               doi="10.5555/pa.0047", access="non-public", **extra),
        record("urn:planetary:0048", "Seismometer event list", "Marsquakes with time and size.",
               doi="10.5555/pa.0048", modified="2031-05-06", **extra),
    ]
    now = copy.deepcopy(live)
    for r in now[:10]:
        r["identifier"] = r["identifier"].replace("urn:planetary:", "pa.mars.") + ".v2"
        r["modified"] = "2031-05-13"
    now[44]["identifier"] = "pa.mars.0045.v2"
    now[46] |= {"identifier": "pa.mars.0047.v2", "accessLevel": "public", "modified": "2031-05-13"}
    del now[46]["rights"]
    now[47]["modified"] = "2031-04-20"
    now[45] |= {"identifier": "pa.mars.0046.v2", "title": "Crater rim elevation profiles, revision 2",
                "modified": "2031-05-13"}
    now.append(record("pa.mars.0049.v1", "Crater rim elevation profiles, revision 3",
                      "Profiles across 655 crater rims, measured again with a new method.", modified="2031-05-13",
                      file="rim-profiles-r3.csv", media="text/csv", **extra))
    return live, now


def _challenges():
    kinds = [("challenge entries", "Entries and scores"), ("software inventory", "Released code, with licenses"),
             ("citizen science observations", "Volunteer readings, checked by staff"),
             ("prototype test results", "Bench and field test results")]
    topics = ["Lunar dust removal", "Water recycling", "Wildfire mapping", "Drone traffic", "Crop yield forecast",
              "Habitat air quality", "Rover path planning", "Light pollution", "Cloud type naming", "Battery safety"]
    live = []
    for topic in topics:
        for kind, about in kinds:
            n = len(live) + 1
            live.append(record(
                f"OI-{n:03}", f"{topic}: {kind}", f"{about} for the {topic.lower()} project.",
                office="Challenge programs office", theme=["challenges", kind.split()[0]],
                period="2027-01-01/2030-12-31", area="Not tied to a place", media="text/csv"))
    now = copy.deepcopy(live)
    now[11]["accessLevel"] = "non-public"  # and no `rights`, so a validator alone would refuse the whole row
    now[11]["modified"] = "2031-05-14"
    for n in (4, 17, 30):
        now[n]["description"] += " Final results added."
        now[n]["modified"] = "2031-05-13"
    del now[25]["distribution"][0]["mediaType"]
    now[25]["modified"] = "2031-05-13"
    now.append(record("OI-041", "Sea ice extent, monthly mean (copy for a challenge)", "Copy used by challenge teams.",
                      office="Challenge programs office", theme=["challenges", "ice"], period="2000-03-01/2031-03-31",
                      area="Global", doi="10.5555/eo.0007", modified="2031-05-13"))
    return live, now


WITHDRAWN = {"challenges": {"OI-008": "Project cancelled", "OI-033": "Merged into the national inventory"}}


def build():
    """{source: (last night's records, tonight's records)}"""
    return {"earth": _earth(), "planetary": _planetary(), "challenges": _challenges()}
