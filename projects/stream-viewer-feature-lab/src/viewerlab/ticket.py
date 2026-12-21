TICKET = {
    "id": "VIEW-214",
    "title": "Watch page: adaptive playback and live chat",
    "problem": "Viewers on slow or unstable connections see frozen video and a chat that falls behind. The watch page should keep the picture moving, step quality down before it stalls, and keep chat usable through a dropped connection.",
    "states": ["Playing on a good connection", "Congested: quality steps down", "Offline: buffering and chat reconnecting", "Chat rejected: reason shown beside the box"],
    "criteria": [
        {"id": "C-PLAY-1", "title": "On a good connection the player reaches a high quality and never stalls", "owner": "Product", "where": "browser"},
        {"id": "C-PLAY-2", "title": "On a congested connection quality steps down before the buffer empties", "owner": "Design", "where": "browser"},
        {"id": "C-PLAY-3", "title": "Going offline shows buffering, and playback resumes when the connection returns", "owner": "QA", "where": "browser"},
        {"id": "C-PLAY-4", "title": "A quality the viewer picked by hand is never changed by Auto", "owner": "Product", "where": "browser"},
        {"id": "C-CHAT-1", "title": "A sent message appears in the feed on the next poll", "owner": "Engineering", "where": "server"},
        {"id": "C-CHAT-2", "title": "After a reconnect chat catches up on exactly the missed messages", "owner": "QA", "where": "server"},
        {"id": "C-CHAT-3", "title": "Spam is slowed, with the wait time shown, not silently dropped", "owner": "Design", "where": "server"},
        {"id": "C-CHAT-4", "title": "Links, blocked phrases and long messages are rejected with a readable reason", "owner": "Product", "where": "server"},
    ],
    "notes": [
        {"role": "Product", "text": "Quality drops are fine; a frozen picture is not. Stall count is the number to watch."},
        {"role": "Design", "text": "Every rejection needs a sentence the viewer understands, shown next to the input, not a toast."},
        {"role": "QA", "text": "Each criterion below has a runnable check. A failing check blocks the release."},
        {"role": "Engineering", "text": "Playback rules are one pure function, chat rules another, both covered by tests in CI."},
    ],
}
