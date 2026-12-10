"""Weekly community programming: signals are counted by code, the model only writes the invite."""

from datetime import date, timedelta

from . import gateway
from .forum import PEOPLE, PUBLIC, TODAY
from .search import Index, embed

LABELS = {"webhook": "webhooks", "crm": "CRM sync", "slow": "dashboard speed"}
WINDOW_DAYS = 14


def _recent(index: Index) -> dict[str, list]:
    since = (TODAY - timedelta(days=WINDOW_DAYS)).isoformat()
    threads = {}
    for tid in sorted(index.vectors):
        posts = index.thread(tid)
        if index.channel[tid] in PUBLIC and max(m.day for m in posts) >= since:
            threads[tid] = posts
    return threads


def signals(index: Index) -> dict:
    threads = _recent(index)
    topics = []
    for key, label in LABELS.items():
        hit = [t for t, posts in threads.items() if index.channel[t] != "announcements"
               and embed(f"{index.titles[t]} {posts[0].text}").get(key, 0) >= 0.3]
        people = {m.author for t in hit for m in threads[t]
                  if not PEOPLE.get(m.author, "").endswith("(team)")}
        if len(hit) >= 2:
            topics.append({"key": key, "label": label, "threads": hit, "people": len(people),
                           "reactions": sum(m.reactions for t in hit for m in threads[t])})
    topics.sort(key=lambda x: (-x["people"], -x["reactions"], x["key"]))
    unanswered = [t for t, posts in threads.items()
                  if index.channel[t] in ("help", "integrations")
                  and "?" in " ".join(m.text for m in posts) + index.titles[t]
                  and not any(m.accepted for m in posts) and len({m.author for m in posts}) == 1]
    showcase = sorted((t for t in threads if index.channel[t] == "show-and-tell"),
                      key=lambda t: -threads[t][0].reactions)
    return {"topics": topics, "unanswered": unanswered, "showcase": showcase,
            "threads_read": len(threads)}


def _source(index: Index, tid: str) -> dict:
    first = index.thread(tid)[0]
    return {"id": first.id, "thread": tid, "title": index.titles[tid], "channel": first.channel,
            "author": PEOPLE.get(first.author, first.author), "text": first.text}


def _next_weekday(wd: int) -> str:
    d: date = TODAY + timedelta(days=(wd - TODAY.weekday()) % 7 or 7)
    return d.strftime("%a %b %-d")


def build(index: Index) -> dict:
    s = signals(index)
    items = []
    if s["topics"]:
        top = s["topics"][0]
        helpers = [m.author for t in top["threads"] for m in index.thread(t) if m.accepted]
        host = PEOPLE.get(helpers[0], helpers[0]) if helpers else "a team member"
        items.append({
            "id": "office-hours", "when": _next_weekday(1),
            "title": f"Office hours: {top['label']}",
            "why": f"{len(top['threads'])} threads from {top['people']} members in the last "
                   f"{WINDOW_DAYS} days, {top['reactions']} reactions.",
            "host": f"Suggested host: {host}, who has an accepted answer on this.",
            "sources": [_source(index, t) for t in top["threads"]]})
    if s["showcase"]:
        t = s["showcase"][0]
        first = index.thread(t)[0]
        items.append({
            "id": "spotlight", "when": _next_weekday(3),
            "title": f"Member spotlight: {index.titles[t]}",
            "why": f"Most reacted-to show-and-tell post ({first.reactions} reactions).",
            "host": f"Invite {PEOPLE.get(first.author, first.author)} to present for 15 minutes.",
            "sources": [_source(index, t)]})
    if s["unanswered"]:
        items.append({
            "id": "unanswered", "when": _next_weekday(0),
            "title": "Nobody left hanging",
            "why": f"{len(s['unanswered'])} questions still have no reply.",
            "host": "Assign to the team before Monday is over.",
            "sources": [_source(index, t) for t in s["unanswered"]]})
    for item in items:
        item["draft"] = (f"{item['when']}: {item['title']}. {item['why']} "
                         "Reply in this thread with your questions.")
        item["writer"] = "offline template"
    return {"items": items, "signals": s}


def polish(item: dict, visitor: str = "") -> dict:
    topics = "; ".join(x["title"] for x in item["sources"])
    reply = gateway.chat(
        "Write a friendly Slack announcement in two short sentences. Use only the facts given. "
        "No links, no prices, no promises.",
        f"Event: {item['title']}\nDate: {item['when']}\nThreads behind it: {topics}",
        90, visitor, timeout=45.0, retries=1)
    if not reply or not reply["text"]:
        why = "model busy" if reply else "model unreachable"
        return {**item, "writer": f"offline template ({why}, try again in a minute)"}
    text = reply["text"].strip().strip('"')
    if any(x in text.lower() for x in ("http", "$", "free ", "%")):
        return {**item, "writer": "offline template (model draft added a link, price or offer)"}
    return {**item, "draft": text, "writer": f"model ({reply['label'] or reply['tier']})"}
