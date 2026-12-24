"""One invented exchange platform: its certificates, backups, findings and migration gates."""

import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

from . import db, hardening, note, wssec

SERVICE = "Eligibility lookup"
SAMPLE = "0000001037"
NEXT_STEP = {
    "wsse:FailedCheck": "issue a new client certificate, import it into the server truststore, then switch signing.",
    "wsse:FailedAuthentication": "import the client's certificate into the server truststore before it signs with it.",
    "wsu:MessageExpired": "check time synchronisation on the sending host.",
    "wsse:InvalidSecurity": "compare the client's WS-Security policy with the service policy.",
}


class Desk:
    def __init__(self):
        now = datetime.now(UTC).replace(microsecond=0)
        db.seed()
        self.dir = Path(tempfile.mkdtemp(prefix="keys-"))
        self.old = wssec.issue("clinic-gateway.example.mil", now - timedelta(days=365), now - timedelta(hours=2))
        self.new = None
        self.signing = self.old
        self.trusted = [self.old[1]]
        self.truststore = self.dir / "server-truststore.p12"
        wssec.write_truststore(self.truststore, self.trusted)
        self.backups = db.Backups()
        self.register = hardening.Register()
        self.skip_log = True
        self.changes = 0
        self.history = []
        self.tested_at_change = None
        self.restore = None
        self.last_call = None
        self.soap_ok_with = None
        self.mapping_fixed = False
        self.parity = None
        self.cut_over = False
        self.log("Loaded the invented exchange platform")

    def log(self, what):
        self.history.insert(0, {"at": datetime.now(UTC).strftime("%H:%M:%S UTC"), "what": what})
        del self.history[40:]

    def change(self, what):
        self.changes += 1
        self.log(what + " (a change: the restore test must be run again)")

    # WS-Security

    def handle(self, xml, now=None):
        """The server side of the SOAP endpoint: returns (http status, reply xml, checks, fault code)."""
        now = now or datetime.now(UTC)
        try:
            operation, fields, checks = wssec.verify(xml, wssec.read_truststore(self.truststore), now)
        except wssec.Fault as f:
            db.log("eligibility", f.code)
            return 500, wssec.fault_xml(f.code, f.reason), f.checks, f.code
        row = db.lookup(fields.get("MemberId", ""))
        db.log("eligibility", "ok" if row else "not found")
        if not row:
            return 500, wssec.fault_xml("soap:Client", "No such member."), checks, "soap:Client"
        reply = {"MemberId": row[0], "Name": row[1], "BirthDate": row[2].isoformat(), "Status": row[3]}
        return 200, wssec.response(operation, reply), checks, None

    def send(self, drill="none"):
        now = datetime.now(UTC)
        sent = now - timedelta(minutes=20) if drill == "slow-clock" else now
        xml = wssec.sign("CheckEligibility", {"MemberId": SAMPLE}, *self.signing, sent)
        if drill == "altered":
            xml = xml.replace(SAMPLE.encode(), b"0000001074")
        status, reply, checks, code = self.handle(xml, now)
        if status == 200:
            self.soap_ok_with = wssec.thumbprint(self.signing[1])
        self.last_call = {"status": status, "fault": code, "checks": checks, "request": xml.decode(),
                          "reply": reply.decode()}
        self.log(f"Request sent: {'200 OK' if status == 200 else code}")
        return self.last_call

    def new_certificate(self):
        now = datetime.now(UTC).replace(microsecond=0)
        self.new = wssec.issue("clinic-gateway.example.mil", now - timedelta(minutes=5), now + timedelta(days=397))
        self.log(f"Generated certificate {wssec.thumbprint(self.new[1])}")

    def import_certificate(self):
        if not self.new:
            raise ValueError("Generate the new certificate first.")
        if self.new[1] not in self.trusted:
            self.trusted.append(self.new[1])
            wssec.write_truststore(self.truststore, self.trusted)
            self.change("Imported the new certificate into the server truststore")

    def switch_signing(self):
        if not self.new:
            raise ValueError("Generate the new certificate first.")
        self.signing = self.new
        self.change("The client now signs with the new certificate")

    def certificates(self):
        now = datetime.now(UTC)
        trusted = {wssec.thumbprint(c) for c in wssec.read_truststore(self.truststore)}
        out = []
        for pair in (self.old, self.new):
            if pair:
                cert = pair[1]
                mark = wssec.thumbprint(cert)
                out.append({"thumbprint": mark, "expires": wssec.stamp(cert.not_valid_after_utc),
                            "expired": cert.not_valid_after_utc < now, "trusted": mark in trusted,
                            "signing": mark == wssec.thumbprint(self.signing[1])})
        return out

    def handover(self, visitor=""):
        call = self.last_call
        if not call or not call["fault"]:
            raise ValueError("Send a request that fails first.")
        failed = next((c for c in call["checks"] if not c["ok"]), {"check": "member lookup", "detail": ""})
        facts = {"service": SERVICE, "fault": call["fault"], "failed_check": failed["check"],
                 "detail": failed["detail"], "next_step": NEXT_STEP.get(call["fault"], "check the request.")}
        return {**note.draft(facts, visitor), "facts": facts}

    # Backups

    def back_up(self):
        b = self.backups.take(skip_message_log=self.skip_log)
        self.tested_at_change = None
        self.restore = None
        self.log(f"Backup job finished with exit {b['exit']}")

    def fix_backup_job(self):
        self.skip_log = False
        self.change("Removed the exclude line from the backup job")

    def damage_backup(self):
        if not self.backups.last:
            raise ValueError("Take a backup first.")
        self.backups.damage()
        self.tested_at_change = None
        self.restore = None
        self.log("Cut the backup file short")

    def test_restore(self):
        if not self.backups.last:
            raise ValueError("Take a backup first.")
        self.restore = self.backups.restore_test(SAMPLE)
        self.tested_at_change = self.changes if self.restore["ok"] else None
        self.log("Restore test " + ("passed" if self.restore["ok"] else "failed"))

    # Findings

    def remediate(self, finding_id):
        command = self.register.remediate(finding_id)
        self.change(command)
        self.register.collect(finding_id)

    def collect(self, finding_id):
        ev = self.register.collect(finding_id)
        self.log(f"Collected evidence for {finding_id}: {ev['output']}")

    # Migration

    def new_platform(self, row):
        member_id = row[0] if self.mapping_fixed else str(int(row[0]))
        return {"MemberId": member_id, "Name": row[1], "BirthDate": row[2].isoformat(), "Status": row[3]}

    def compare(self):
        with db.connect() as c:
            rows = c.execute("select m.member_id, m.name, m.born, e.status from member m"
                             " join eligibility e using (member_id) order by 1 limit 200").fetchall()
        differences = []
        for row in rows:
            old = {"MemberId": row[0], "Name": row[1], "BirthDate": row[2].isoformat(), "Status": row[3]}
            new = self.new_platform(row)
            differences += [{"field": k, "legacy": old[k], "new": new[k]} for k in old if old[k] != new[k]]
        self.parity = {"compared": len(rows), "differences": len(differences), "examples": differences[:3]}
        self.log(f"Compared {len(rows)} replies: {len(differences)} differences")

    def fix_mapping(self):
        self.mapping_fixed = True
        self.parity = None
        self.change("Member id is now kept as text on the new platform")

    def gates(self):
        findings = self.register.rows()
        overdue = [f["id"] for f in findings if f["status"] == "overdue"]
        return [
            {"gate": "A signed request succeeds with the certificate now in use",
             "ok": self.soap_ok_with == wssec.thumbprint(self.signing[1])},
            {"gate": "A restore test passed after the last change", "ok": self.tested_at_change == self.changes},
            {"gate": "No STIG or IAVM item is overdue", "ok": not overdue},
            {"gate": "New platform replies match the legacy replies",
             "ok": bool(self.parity) and self.parity["differences"] == 0},
        ]

    def cut(self):
        if not all(g["ok"] for g in self.gates()):
            raise ValueError("Cut over refused: a gate is still red.")
        self.cut_over = True
        self.log(f"{SERVICE} marked as cut over")

    def state(self):
        b = self.backups.last
        gates = self.gates()
        return {
            "service": SERVICE,
            "certificates": self.certificates(),
            "call": self.last_call,
            "backup": b and {"command": b["command"], "exit": b["exit"], "bytes": b["bytes"],
                             "at": b["at"].strftime("%H:%M:%S UTC")},
            "restore": self.restore,
            "restore_current": self.tested_at_change == self.changes,
            "exclude_line": self.skip_log,
            "findings": self.register.rows(),
            "gates": gates,
            "parity": self.parity,
            "cut_over": self.cut_over,
            "history": self.history,
        }
