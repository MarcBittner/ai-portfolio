"""Made-up coding sessions. Each lists the facts its next step needs, written before the strategies were run."""


def listing(prefix: str, n: int) -> str:
    return "\n".join(f"{prefix}/part{i:02d}.tsx  {120 + i * 7} bytes  unchanged" for i in range(n))


def log(n: int, last: str) -> str:
    return "\n".join(f"step {i:02d} ok  bundling chunk {i}" for i in range(n)) + "\n" + last


def turns(*pairs: tuple[str, str]) -> list[dict]:
    return [{"role": r, "text": t} for r, t in pairs]


CASES = [
    {
        "id": "booking",
        "title": "Booking app: add a cancel button",
        "next": "Add the cancel button without breaking the rules set at the start.",
        "facts": ["never change the database schema", "src/routes/bookings.ts", "cancelled_at"],
        "turns": turns(
            ("system", "You are a coding agent. Edit the project in small steps."),
            ("user", "Build a cancel button for bookings. Never change the database schema, the column cancelled_at already exists."),
            ("assistant", "I will read the project."),
            ("tool", listing("src/components", 30)),
            ("assistant", "Edited src/routes/bookings.ts to add a cancel handler."),
            ("tool", log(35, "build finished")),
            ("assistant", "The handler sets cancelled_at. Next is the button."),
            ("user", "Looks good, add the button to the list page."),
            ("tool", listing("src/pages", 8)),
            ("assistant", "Opening the list page."),
        ),
    },
    {
        "id": "build-error",
        "title": "Broken build: fix the import",
        "next": "Fix the build error that was reported several turns ago.",
        "facts": ["Cannot find module './lib/money'", "src/checkout/Total.tsx"],
        "turns": turns(
            ("user", "The preview is blank. Find out why."),
            ("assistant", "Running the build."),
            ("tool", log(20, "error: Cannot find module './lib/money' imported from src/checkout/Total.tsx")),
            ("assistant", "I will check which files exist."),
            ("tool", listing("src/lib", 40)),
            ("assistant", "There is no money file under src/lib."),
            ("tool", listing("src/checkout", 25)),
            ("user", "Go on."),
            ("assistant", "Looking at the git history."),
            ("tool", log(30, "history read")),
        ),
    },
    {
        "id": "port",
        "title": "Settings read early, needed late",
        "next": "Write the client that calls the local API.",
        "facts": ["API_PORT=8787", "/api/v2"],
        "turns": turns(
            ("user", "Wire the front end to the API. Read the settings first."),
            ("assistant", "Reading .env and the server file."),
            ("tool", "NODE_ENV=development\nAPI_PORT=8787\nLOG_LEVEL=info\nrouter mounted at /api/v2"),
            ("assistant", "Settings read. Now the components."),
            ("tool", listing("src/components", 45)),
            ("assistant", "Edited src/components/part03.tsx to show a spinner."),
            ("tool", log(30, "build finished")),
            ("assistant", "Spinner works."),
            ("user", "Now write the API client."),
            ("assistant", "Writing the client."),
        ),
    },
    {
        "id": "preference",
        "title": "A wish said in passing",
        "next": "Style the new page the way the user asked earlier.",
        "facts": ["plain CSS modules", "signup.module.css"],
        "turns": turns(
            ("user", "Make a signup page."),
            ("assistant", "I can use a component library."),
            ("user", "I would rather have plain CSS modules, no library."),
            ("assistant", "Created src/signup/signup.module.css and the form."),
            ("tool", log(45, "preview ready")),
            ("assistant", "The form renders."),
            ("tool", listing("src/signup", 30)),
            ("user", "Add a second page for password reset in the same style."),
            ("assistant", "Starting the reset page."),
            ("tool", listing("src/reset", 6)),
        ),
    },
    {
        "id": "decision",
        "title": "A design choice that must hold",
        "next": "Add the export endpoint in line with the earlier choice.",
        "facts": ["streaming CSV instead of building the file in memory", "Do not add new dependencies"],
        "turns": turns(
            ("system", "Do not add new dependencies without asking."),
            ("user", "Reports time out. Fix the export."),
            ("assistant", "Profiling the report query."),
            ("tool", log(50, "query took 41 s, 900000 rows")),
            ("assistant", "We will use streaming CSV instead of building the file in memory."),
            ("tool", listing("src/reports", 35)),
            ("assistant", "Edited src/reports/export.ts."),
            ("user", "Now the same for invoices."),
            ("assistant", "Reading the invoice route."),
            ("tool", listing("src/invoices", 10)),
        ),
    },
]
