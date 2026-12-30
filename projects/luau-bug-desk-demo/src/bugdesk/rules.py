import re

from .luau import blank, blocks, line_of

PLACES = {
    "server": "Script in ServerScriptService",
    "client": "LocalScript in StarterPlayerScripts",
    "gui": "LocalScript in StarterGui",
    "module": "ModuleScript in ReplicatedStorage",
}
CLIENT = ("client", "gui")

# rule id: (rank, title, why in plain words, fix, documentation page to write)
RULES = {
    "client-datastore": (
        1,
        "Saved data is read or written from the player's own device",
        "DataStores only work on the server. A LocalScript runs on the player's device, so the request is refused. Ask the server through a RemoteEvent, and let the server decide what is saved.",
        '-- LocalScript\nReplicatedStorage:WaitForChild("RequestSave"):FireServer()\n\n-- Script in ServerScriptService\nReplicatedStorage.RequestSave.OnServerEvent:Connect(function(player)\n\tsaveFromServerValues(player)\nend)',
        "Saving data: what runs on the server",
    ),
    "server-localplayer": (
        1,
        "A server script asks for LocalPlayer",
        "LocalPlayer exists only on a player's device. On the server it is nil, so the next dot after it fails. Take the player from an event instead.",
        'Players.PlayerAdded:Connect(function(player)\n\tplayer.CharacterAdded:Connect(function(character)\n\t\tprint(character.Name, "spawned")\n\tend)\nend)',
        "Server and client: who can see what",
    ),
    "loop-no-wait": (
        1,
        "A loop never pauses",
        "A while true loop with no pause keeps the thread for itself. The game freezes and the engine stops the script. Pause inside the loop, or better, react to an event.",
        "while true do\n\ttask.wait(1)\n\tupdateRound()\nend",
        "Loops, task.wait and events",
    ),
    "remote-trust": (
        1,
        "The server believes a number sent by the player",
        "A player can fire a RemoteEvent with any value they like. If the server adds it to coins or damage, they can give themselves anything. Send what the player wants to do; let the server look up the amount.",
        'local PRICE = { sword = 100 }\n\nremote.OnServerEvent:Connect(function(player, item)\n\tlocal price = type(item) == "string" and PRICE[item]\n\tlocal coins = player.leaderstats.Coins\n\tif price and coins.Value >= price then\n\t\tcoins.Value -= price\n\tend\nend)',
        "RemoteEvents: never trust the client",
    ),
    "datastore-no-pcall": (
        2,
        "A save or load can fail and nothing catches it",
        "DataStore requests go over the network and sometimes fail. Without pcall the error stops the script, and the player's progress can be lost without a word.",
        'local ok, result = pcall(function()\n\treturn store:UpdateAsync(key, function(old)\n\t\treturn coins\n\tend)\nend)\nif not ok then\n\twarn("save failed for", key, result)\nend',
        "Saving data that survives failures",
    ),
    "no-bind-to-close": (
        2,
        "The last player's data can be lost at shutdown",
        "The script saves when a player leaves, but a closing server may stop before that save ends. BindToClose holds the server open until the saves are done.",
        "game:BindToClose(function()\n\tfor _, player in Players:GetPlayers() do\n\t\tsave(player)\n\tend\nend)",
        "Saving data that survives failures",
    ),
    "no-wait-for-child": (
        2,
        "The device may not have the object yet",
        "Objects reach a player's device a moment after the game starts. Reaching for one by dot can fail on slow devices and work on yours. WaitForChild waits for it.",
        'local remote = ReplicatedStorage:WaitForChild("BuyItem", 10)\nif not remote then\n\twarn("BuyItem never arrived")\n\treturn\nend',
        "Loading order on the client",
    ),
    "touched-unchecked": (
        2,
        "Touched fires for anything, not only players",
        "A loose part or an accessory can touch the brick. It has no Humanoid beside it, so reading one fails. Check before using it.",
        'brick.Touched:Connect(function(hit)\n\tlocal humanoid = hit.Parent:FindFirstChildOfClass("Humanoid")\n\tif not humanoid then\n\t\treturn\n\tend\n\thumanoid:TakeDamage(10)\nend)',
        "Touched events and Humanoid checks",
    ),
    "old-wait": (
        3,
        "Old scheduling calls",
        "wait, spawn and delay are the old forms and can run late on a busy server. The task library does the same job on time.",
        "task.wait(1)\ntask.spawn(work)\ntask.delay(5, work)",
        "Loops, task.wait and events",
    ),
}

LOG = [
    (r"exhausted allowed execution time", "A loop ran too long without pausing.", {"loop-no-wait"}),
    (r"Infinite yield possible on", "WaitForChild is waiting for something that never appears: check the spelling and which side creates it.", {"no-wait-for-child"}),
    (r"is not a valid member of", "The object was not there under that name when the line ran.", {"no-wait-for-child"}),
    (r"attempt to index nil with", "Something before the dot is nil.", {"server-localplayer", "touched-unchecked", "no-wait-for-child"}),
    (r"DataStore request was added to (?:the )?queue", "Too many save requests in a short time; save less often.", {"datastore-no-pcall"}),
    (r"Studio access to API|403: Cannot write to DataStore", "Studio is not allowed to reach DataStores: turn on API access in the game's security settings.", set()),
    (r"DataStoreService|DataStore request", "A data request failed.", {"datastore-no-pcall", "client-datastore"}),
]


def _each(pattern: str, code: str):
    return (m.start() for m in re.finditer(pattern, code))


def check(source: str, place: str) -> list[dict]:
    code = blank(source)
    tree = blocks(code)
    found: dict[str, list[int]] = {}

    def hit(rule: str, at: int) -> None:
        found.setdefault(rule, []).append(line_of(code, at))

    functions = [(s, e) for kind, s, e in tree if kind == "function"]
    guarded = []
    for m in re.finditer(r"\bx?pcall\s*\(", code):
        inside = [e for s, e in functions if m.end() <= s <= m.end() + 1]
        guarded.append((m.start(), inside[0] if inside else code.find("\n", m.end()) % (len(code) + 1)))

    store_call = r":(?:GetAsync|SetAsync|UpdateAsync|IncrementAsync|RemoveAsync)\b"
    if "DataStoreService" in source:
        if place in CLIENT:
            for at in _each(r"\bGetService\s*\(\s*[\"']", code):
                if source[at:].split(")")[0].endswith(("DataStoreService\"", "DataStoreService'")):
                    hit("client-datastore", at)
        for at in _each(store_call, code):
            by_name = re.search(r"pcall\s*\(\s*[\w.]+\s*$", code[max(0, at - 80):at])
            if not by_name and not any(s <= at < e for s, e in guarded):
                hit("datastore-no-pcall", at)
        if place == "server" and "PlayerRemoving" in code and "BindToClose" not in code:
            hit("no-bind-to-close", code.find("PlayerRemoving"))

    if place == "server":
        for at in _each(r"\.LocalPlayer\b", code):
            hit("server-localplayer", at)

    for kind, start, end in tree:
        if kind == "do" and re.search(r"\bwhile\s+(?:true|1)\s*$", code[:start]):
            body = code[start:end]
            if not re.search(r"\bwait\s*\(|:Wait\s*\(|\bbreak\b|\breturn\b|\byield\s*\(", body):
                hit("loop-no-wait", start)

    if place in CLIENT:
        for at in _each(r"\b(?:ReplicatedStorage|PlayerGui)\.(?!WaitForChild|FindFirstChild)\w+", code):
            hit("no-wait-for-child", at)

    for m in re.finditer(r"OnServerEvent\s*:\s*Connect\s*\(\s*function\s*\(([^)]*)\)", code):
        names = [p.split(":")[0].strip() for p in m.group(1).split(",")][1:]
        end = next((e for s, e in functions if s >= m.start()), len(code))
        body = code[m.end():end]
        for name in filter(None, names):
            used = re.search(rf"(?:[+\-]=?|TakeDamage\s*\(|Value\s*=)\s*{re.escape(name)}\b", body)
            if used and not re.search(rf"type(?:of)?\s*\(\s*{re.escape(name)}\s*\)|math\.clamp\s*\(\s*{re.escape(name)}\b", body):
                hit("remote-trust", m.end() + used.start())

    for m in re.finditer(r"\bTouched\s*:\s*Connect\s*\(\s*function\b", code):
        end = next((e for s, e in functions if s >= m.start()), len(code))
        body = code[m.start():end]
        direct = re.search(r"\.Parent\.Humanoid\b|FindFirstChild(?:OfClass)?\s*\([^)]*\)\s*[.:]", body)
        if direct:
            hit("touched-unchecked", m.start() + direct.start())

    for at in _each(r"(?<![\w.:])(?:wait|spawn|delay)\s*\(", code):
        if not re.search(r"function\s+$", code[:at]):
            hit("old-wait", at)

    out = []
    for rule, lines in found.items():
        rank, title, why, fix, page = RULES[rule]
        out.append({"rule": rule, "rank": rank, "title": title, "why": why, "fix": fix, "page": page,
                    "lines": sorted(set(lines))})
    return sorted(out, key=lambda f: (f["rank"], f["lines"][0]))


def read_log(log: str) -> list[dict]:
    out = []
    for text in log.splitlines():
        for pattern, meaning, rules in LOG:
            if re.search(pattern, text, re.IGNORECASE):
                at = re.search(r"(?::|\bLine )(\d+)\b", text)
                out.append({"text": text.strip()[:240], "meaning": meaning, "rules": sorted(rules),
                            "line": int(at.group(1)) if at else None})
                break
    return out
