import base64
import pickle
import sqlite3
import subprocess

TABLE = "spend_logs"


class Store:
    def __init__(self) -> None:
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.executescript(
            "CREATE TABLE keys(key TEXT PRIMARY KEY, team TEXT, role TEXT);"
            "CREATE TABLE spend_logs(team TEXT, model TEXT, usd REAL, note TEXT);"
            "CREATE TABLE models(name TEXT, provider TEXT, api_base TEXT, tier TEXT);"
            "INSERT INTO keys VALUES('sk-team-a-7f3c','team-a','user'),('sk-team-b-91d2','team-b','user'),('sk-admin-sample','*','admin');"
            "INSERT INTO spend_logs VALUES('team-a','gpt-mini',4.2,'churn model batch'),"
            "('team-b','gpt-mini',11.9,'payroll summariser, prod');"
            "INSERT INTO models VALUES('gpt-mini','openai','https://api.provider.example/v1','public'),"
            "('claude-lite','anthropic','https://api.provider2.example/v1','public');")
        self.minted = 0

    def key_owner(self, token: str) -> dict | None:
        row = self.db.execute("SELECT team, role FROM keys WHERE key = ?", (token,)).fetchone()
        return {"team": row[0], "role": row[1]} if row else None

    def mint_key(self, team: str, role: str) -> str:
        if self.minted >= 200:
            raise ValueError("sample key limit reached")
        self.minted += 1
        key = f"sk-{team}-{self.minted:03d}"
        self.db.execute("INSERT INTO keys VALUES(?,?,?)", (key, team, role))
        return key

    def spend_for(self, team: str) -> list[tuple]:
        return self.db.execute(f"SELECT team, model, usd, note FROM {TABLE} WHERE team = ?", (team,)).fetchall()

    def model_info(self, model: str) -> list[tuple]:
        query = "SELECT name, provider, api_base, tier FROM models WHERE name = '%s'" % model
        return self.db.execute(query).fetchall()

    def load_cached(self, blob: str):
        return pickle.loads(base64.b64decode(blob))


def build_info() -> str:
    out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=False)
    return out.stdout.strip() or "unknown"
