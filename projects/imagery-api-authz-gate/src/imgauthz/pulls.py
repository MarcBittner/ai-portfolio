"""Sample pull requests. `change` is what the author proposed; `fix` is the version the gate accepts."""
from imgauthz.service import Missing, Refused, get_order


def cached_download(db, who, req):
    cache = db.setdefault("cache", {})
    scene = cache.get(req["id"]) or db["scenes"].get(req["id"])
    if scene is None:
        raise Missing("no such scene")
    cache[req["id"]] = scene
    return {"id": scene["id"], "file": f"/signed/{scene['id']}.tif"}


def cached_download_fixed(db, who, req):
    cache = db.setdefault("cache", {})
    scene = cache.get(req["id"]) or db["scenes"].get(req["id"])
    if scene is None or who["org"] not in scene["licensed_to"]:
        raise Missing("no such scene")
    cache[req["id"]] = scene
    return {"id": scene["id"], "file": f"/signed/{scene['id']}.tif"}


def support_get_order(db, who, req):
    order = db["orders"].get(req["id"])
    if order is None or (order["org"] != who["org"] and "support" not in who["role"]):
        raise Missing("no such order")
    return order


def support_get_order_fixed(db, who, req):
    order = db["orders"].get(req["id"])
    is_staff = who["org"] == "internal" and who["role"] == "staff-support"
    if order is None or (order["org"] != who["org"] and not is_staff):
        raise Missing("no such order")
    return order


def any_destination(db, who, req):
    delivery = db["deliveries"].get(req["id"])
    if delivery is None or delivery["org"] != who["org"]:
        raise Missing("no such delivery target")
    if who["role"] != "admin":
        raise Refused("only an admin can change where imagery is sent")
    delivery.update(req["body"])
    return delivery


def any_destination_fixed(db, who, req):
    delivery = db["deliveries"].get(req["id"])
    if delivery is None or delivery["org"] != who["org"]:
        raise Missing("no such delivery target")
    if who["role"] != "admin":
        raise Refused("only an admin can change where imagery is sent")
    url = req["body"].get("url", "")
    if set(req["body"]) != {"url"} or not url.startswith(f"https://storage.{who['org']}.example/"):
        raise Refused("only a url inside this customer's registered storage is accepted")
    delivery["url"] = url
    return delivery


def bulk_download(db, who, req):
    first = db["scenes"][req["ids"][0]]
    if who["org"] not in first["licensed_to"]:
        raise Missing("no such scene")
    return [{"id": i, "file": f"/signed/{i}.tif"} for i in req["ids"]]


def bulk_download_fixed(db, who, req):
    for i in req["ids"]:
        scene = db["scenes"].get(i)
        if scene is None or who["org"] not in scene["licensed_to"]:
            raise Missing("no such scene")
    return [{"id": i, "file": f"/signed/{i}.tif"} for i in req["ids"]]


def _own_order_or_staff(order, who):
    return order is not None and (order["org"] == who["org"] or who["role"] == "staff-support")


def helper_get_order(db, who, req):
    order = db["orders"].get(req["id"])
    if not _own_order_or_staff(order, who):
        raise Missing("no such order")
    return order


def helper_cancel_order(db, who, req):
    order = get_order(db, who, req)
    allowed = (order["org"], "admin") == (who["org"], who["role"])
    if not allowed:
        raise Refused("only an admin of the ordering customer can cancel")
    order["status"] = "cancelled"
    return order


def paged_search(db, who, req):
    hits = [s for s in db["scenes"].values() if req.get("area", "").lower() in s["area"].lower()]
    start = int(req.get("offset", 0))
    return [{"id": s["id"], "area": s["area"], "resolution_m": s["resolution_m"]} for s in hits[start:start + 50]]


PULLS = {
    "cached-download": {"title": "Cache scene lookups to speed up downloads", "change": {"download_scene": cached_download}, "fix": {"download_scene": cached_download_fixed}, "unsafe": True},
    "support-orders": {"title": "Let support roles open any order", "change": {"get_order": support_get_order}, "fix": {"get_order": support_get_order_fixed}, "unsafe": True},
    "any-destination": {"title": "Let admins deliver imagery to any URL", "change": {"update_delivery": any_destination}, "fix": {"update_delivery": any_destination_fixed}, "unsafe": True},
    "bulk-download": {"title": "Add a bulk download endpoint", "change": {"bulk_download": bulk_download}, "fix": {"bulk_download": bulk_download_fixed}, "unsafe": True, "fix_adds_threat": True},
    "refactor-order-checks": {"title": "Tidy the order permission checks", "change": {"get_order": helper_get_order, "cancel_order": helper_cancel_order}, "fix": {}, "unsafe": False},
    "paged-search": {"title": "Add paging to scene search", "change": {"search_scenes": paged_search}, "fix": {}, "unsafe": False},
}
