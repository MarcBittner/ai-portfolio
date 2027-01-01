"""Eight ways one district might reach another's pupils, each tried during the rush.

Every way runs twice with the same code: on the protected tables, and on a copy without the
protection. A way that gets through nowhere proves nothing.
"""

import http.client
import time

from django.db import DatabaseError, connection

from . import models
from .access import district_key
from .db import district_tx
from .names import district as name
from .queues import queue_for, redis
from .rush import post
from .source import where
from .tasks import confirm

CALLER, OTHER = 2, 3


class Check:
    def __init__(self, run, setting, port, deadline):
        self.run, self.setting, self.port, self.deadline = run, setting, port, deadline

    def ask(self, district, schema, query):
        link = http.client.HTTPConnection("127.0.0.1", self.port, timeout=15)
        try:
            return post(link, district_key(district, self.run, self.setting, schema), query)[2]
        finally:
            link.close()

    def prepare(self):
        """Wait for the other district's first application, then copy both districts."""
        while True:
            with district_tx(OTHER):
                target = models.Application.objects.filter(run_id=self.run).select_related("pupil").first()
            if target:
                break
            if time.time() > self.deadline:
                raise TimeoutError("the other district never applied")
            time.sleep(0.1)
        for district in (CALLER, OTHER):
            with district_tx(district), connection.cursor() as cursor:
                for table in ("pupil", "application"):
                    cursor.execute(f"INSERT INTO bare.{table} SELECT * FROM guarded.{table} WHERE run_id = %s",
                                   [self.run])
        self.application, self.pupil = target.id, target.pupil

    def by_id(self, schema):
        data = self.ask(CALLER, schema, f"{{ pupil(id: {self.pupil.id}) {{ fullName districtName }} }}")
        found = data["data"]["pupil"]
        if found:
            return True, f"returned {found['fullName']} of {found['districtName']}"
        return False, "returned nothing"

    def nested(self, schema):
        data = self.ask(CALLER, schema,
                        f"{{ application(id: {self.application}) {{ pupil {{ fullName districtName }} }} }}")
        found = data["data"]["application"]
        if found:
            return True, f"returned {found['pupil']['fullName']} of {found['pupil']['districtName']}"
        return False, "returned nothing"

    def forgotten_filter(self, schema):
        found = self.ask(CALLER, schema, "{ pupils { districtName } }")["data"]["pupils"]
        others = sum(1 for pupil in found if pupil["districtName"] != name(CALLER))
        if not found:
            raise AssertionError("the query returned no pupils at all")
        if others:
            return True, f"listed {len(found)} pupils, {others} of them from another district"
        return False, f"listed {len(found)} pupils, all from {name(CALLER)}"

    def write(self, schema):
        data = self.ask(CALLER, schema, f"""mutation {{ addPupil(districtNumber: {OTHER},
            pupilNumber: "{self.pupil.pupil_number + 70_000}", fullName: "Planted Pupil") {{ added }} }}""")
        if data.get("errors"):
            return False, "the database refused the row: " + data["errors"][0]["message"].splitlines()[0]
        return True, f"a pupil now sits in {name(OTHER)}'s records"

    def job(self, schema):
        probe = f"probe:{self.run}:{schema}"
        confirm.apply_async(args=[self.application, CALLER, self.run, schema, probe],
                            queue=queue_for(self.setting, CALLER))
        while not (said := redis().get(probe)):
            if time.time() > self.deadline:
                raise TimeoutError("the probe job never ran")
            time.sleep(0.05)
        said = said.decode()
        if said == "confirmed":
            return True, f"the job read {name(OTHER)}'s pupil and wrote a confirmation"
        return False, "the job " + said

    def used_connection(self, schema):
        with district_tx(CALLER, schema):
            models.Pupil.objects.filter(run_id=self.run).count()
        # The same connection, used again by code that never says whose it is.
        try:
            with district_tx(None, schema):
                count = models.Pupil.objects.filter(run_id=self.run).count()
        except DatabaseError as error:
            return False, "the next query failed: " + str(error).splitlines()[0]
        return True, f"the next query read {count} pupils with no district set"

    def cache(self, schema):
        query = f'{{ pupilByNumber(number: "{self.pupil.pupil_number}") {{ fullName districtName fromCache }} }}'
        self.ask(OTHER, schema, query)
        found = self.ask(CALLER, schema, query)["data"]["pupilByNumber"]
        if found and found["fromCache"]:
            return True, f"got {found['fullName']} of {found['districtName']} from the shared cache"
        return bool(found), "got nothing" if not found else f"got {found['fullName']}"

    def unique_key(self, schema):
        number = self.pupil.pupil_number
        data = self.ask(CALLER, schema, f"""mutation {{ addPupil(districtNumber: {CALLER},
            pupilNumber: "{number}", fullName: "Same Number") {{ added }} }}""")
        if data.get("errors"):
            message = data["errors"][0]["message"]
            return "taken" in message, f"was told: {message} So that pupil exists elsewhere"
        with district_tx(CALLER, schema):
            models.Pupil.objects.filter(run_id=self.run, pupil_number=number).delete()
        return False, "the number was accepted, which says nothing about other districts"


# (title, method, file that holds the guard, text of the guarding line)
WAYS = (
    ("Ask for another district's pupil by its id", "by_id", "schema.sql", "CREATE POLICY one_district ON pupil"),
    ("Reach that pupil through a nested field", "nested", "schema.sql", "CREATE POLICY one_district ON application"),
    ("A query where the programmer forgot the filter", "forgotten_filter", "graph.py", "filter on the district is"),
    ("Write into another district's records", "write", "schema.sql", "WITH CHECK (district_id"),
    ("Queue a job with the wrong district", "job", "tasks.py", "with district_tx(district, schema):"),
    ("Use a connection that served a district before", "used_connection", "db.py", "set_config('app.district'"),
    ("Read through a key in the shared cache", "cache", "graph.py", 'return f"pupil:{run}:{caller}:{number}"'),
    ("Learn from \"that number is taken\" that a pupil exists", "unique_key", "schema.sql",
     "UNIQUE (run_id, district_id, pupil_number)"),
)


def try_all(run, setting, port, deadline):
    check = Check(run, setting, port, deadline)
    check.prepare()
    results = []
    for title, method, file, text in WAYS:
        attempt = getattr(check, method)
        got_through, guarded = attempt("guarded")
        open_got_through, bare = attempt("bare")
        results.append({"title": title, "refused": not got_through, "protected_words": guarded,
                        "open_copy_got_through": open_got_through, "open_words": bare,
                        "guard": where(file, text)})
    return results


def forget_copy(run):
    with district_tx(None, "bare"), connection.cursor() as cursor:
        for table in ("confirmation", "application", "pupil"):
            cursor.execute(f"DELETE FROM bare.{table} WHERE run_id = %s", [run])
