"""Replies a visitor can send in one click."""

PLACES = {
    "LD-4821": ("Jackson, MS", "tomorrow around 9am"),
    "LD-5107": ("Fort Wayne, IN", "at 2pm today"),
    "LD-5344": ("Las Vegas, NV", "tomorrow at 8pm"),
    "LD-5620": ("Knoxville, TN", "at 9pm today"),
}


def replies(load: dict) -> list[dict]:
    city, eta = PLACES[load["id"]]
    name = load["dispatcher"]
    return [
        {"label": "Clear answer", "text": f"This is {name}. We're just past {city}. Should deliver {eta}."},
        {"label": "No ETA", "text": f"{name} here. Still rolling, we're near {city}."},
        {"label": "ETA only", "text": f"We'll get there {eta}."},
        {"label": "Impossible ETA", "text": f"We're in {city}, we'll be there at 8:30am today."},
        {"label": "Wrong load", "text": f"That's LD-9310 you want. We're at {city}, delivering {eta}."},
    ]
