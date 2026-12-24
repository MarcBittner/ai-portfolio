"""List the projected systems a US office file may be in: python tools/build_systems.py. Needs pyproj."""

import json
import re
import warnings
from pathlib import Path

from pyproj import CRS
from pyproj.aoi import AreaOfInterest
from pyproj.database import query_crs_info
from pyproj.enums import PJType

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[1]
SKIP = (
    r"BLM|MTM|Canada|Quebec|Alberta|Ontario|MTQ|Brunswick|"
    r"Lakes|Offshore|Conus|Shackleford|BC Albers|NCRS|USFS|Oblique"
)
NAME = re.compile(r"^(NAD27|NAD83|WGS 84)(\([\w ]+\))? / (.+)$")
KINDS = ("lcc", "tmerc", "utm", "aea")
infos = query_crs_info(
    auth_name="EPSG",
    pj_types=PJType.PROJECTED_CRS,
    area_of_interest=AreaOfInterest(-124.8, 24.5, -66.9, 49.4),
    contains=False,
)
systems, aliases = {}, {}
for info in infos:
    m = NAME.match(info.name)
    if not m or re.search(SKIP, info.name):
        continue
    datum, realization, zone = m.groups()
    if realization in ("(CSRS)", "(CORS96)"):
        continue
    if datum == "WGS 84" and not zone.startswith("UTM zone 1") or "S" == zone[-1] and "UTM" in zone:
        continue
    if realization or datum == "WGS 84":
        aliases[info.code] = f"NAD83 / {zone}"
        continue
    crs = CRS(int(info.code))
    proj4 = crs.to_proj4()
    if not re.search(r"\+proj=(" + "|".join(KINDS) + ") ", proj4):
        continue
    a = info.area_of_use
    if a.west < -130:
        a = a._replace(west=-130.0)
    proj4 = re.sub(r" \+(datum=\w+|no_defs|type=crs|nadgrids=\S+)", "", proj4)
    if "+ellps" not in proj4 and "+a=" not in proj4:
        proj4 += " +ellps=" + ("clrk66" if datum == "NAD27" else "GRS80")
    systems[info.code] = {"name": info.name, "proj4": proj4, "area": [a.west, a.south, a.east, a.north]}
by_name = {s["name"]: code for code, s in systems.items()}
aliases = {code: by_name[name] for code, name in aliases.items() if name in by_name}
out = {"systems": systems, "aliases": aliases}
(ROOT / "web/src/data/systems.json").write_text(json.dumps(out, indent=0, separators=(",", ":")))
print(len(systems), len(aliases))
