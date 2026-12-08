from board_gov import auth, data


def login(client, name, ws="testworkspace01"):
    email = data.email(name)
    h = {"x-workspace": ws}
    r = client.post("/api/login", json={"email": email, "password": data.DEMO_PASSWORD}, headers=h)
    assert r.status_code == 200, r.text
    code = auth.totp(auth.totp_secret_for(email))
    r = client.post("/api/mfa", json={"pending": r.json()["pending"], "code": code}, headers=h)
    assert r.status_code == 200, r.text
    return {**h, "authorization": "Bearer " + r.json()["token"]}


def mid(key):
    return data.uid("meeting", key)
