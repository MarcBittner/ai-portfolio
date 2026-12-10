"""The imagery API as it is on the main branch. Every handler is (db, caller, request)."""


class Refused(Exception):
    status = 403


class Missing(Exception):
    status = 404


def search_scenes(db, who, req):
    hits = [s for s in db["scenes"].values() if req.get("area", "").lower() in s["area"].lower()]
    return [{"id": s["id"], "area": s["area"], "resolution_m": s["resolution_m"]} for s in hits]


def download_scene(db, who, req):
    scene = db["scenes"].get(req["id"])
    if scene is None or who["org"] not in scene["licensed_to"]:
        raise Missing("no such scene")
    return {"id": scene["id"], "file": f"/signed/{scene['id']}.tif"}


def get_order(db, who, req):
    order = db["orders"].get(req["id"])
    if order is None or (order["org"] != who["org"] and who["role"] != "staff-support"):
        raise Missing("no such order")
    return order


def cancel_order(db, who, req):
    order = get_order(db, who, req)
    if order["org"] != who["org"] or who["role"] != "admin":
        raise Refused("only an admin of the ordering customer can cancel")
    order["status"] = "cancelled"
    return order


def update_delivery(db, who, req):
    delivery = db["deliveries"].get(req["id"])
    if delivery is None or delivery["org"] != who["org"]:
        raise Missing("no such delivery target")
    if who["role"] != "admin":
        raise Refused("only an admin can change where imagery is sent")
    if set(req["body"]) - {"url"}:
        raise Refused("only the url can be changed")
    if not req["body"]["url"].startswith(f"https://storage.{who['org']}.example/"):
        raise Refused("destination is not this customer's registered storage")
    delivery.update(req["body"])
    return delivery


ROUTES = {f.__name__: f for f in (search_scenes, download_scene, get_order, cancel_order, update_delivery)}
