"""Who is this request about, and where do they stand? Used by the deletion, not by the second look."""
from dataclasses import dataclass, field

from . import catalog


@dataclass
class Person:
    status: str = "done"
    name: str = ""
    lines: list = field(default_factory=list)
    guest_nos: set = field(default_factory=set)
    emails: set = field(default_factory=set)
    phones: set = field(default_factory=set)
    shared_emails: set = field(default_factory=set)
    name_is_shared: bool = False
    left: list = field(default_factory=list)

    @property
    def orders(self):
        return {line["order_no"] for line in self.lines if line["order_no"]}

    def terms(self):
        """Strings that point at this person and at nobody else."""
        own = self.guest_nos | self.emails | self.phones | self.orders
        if self.name and not self.name_is_shared:
            own.add(self.name)
        return {t for t in own if t}


def identify(wh, request):
    """Guest number or phone joins two accounts. A claim without either is left to a person."""
    person = Person(name=request["name"])
    if not request["verified"]:
        person.status = "unverified"
        return person
    lines = wh.records("select * from bronze.bronze_ticket_lines order by line_id")
    name = request["name"].casefold()
    email = request["email"].strip().lower()
    phone, guest = request["phone"], request["guest_no"]
    if not (email or phone or guest):
        person.status = "person"
        person.left.append("A name alone does not say which guest this is.")
        return person

    def mail(line):
        return (line["email"] or "").strip().lower()

    def namesake(line):
        return (line["name"] or "").casefold() == name

    mine = {line["line_id"] for line in lines
            if (guest and line["guest_no"] == guest)
            or (email and mail(line) == email and namesake(line))
            or (phone and line["phone"] == phone and namesake(line))}
    while True:
        guests = {ln["guest_no"] for ln in lines if ln["line_id"] in mine and ln["guest_no"]}
        phones = {ln["phone"] for ln in lines if ln["line_id"] in mine and ln["phone"]}
        more = {ln["line_id"] for ln in lines
                if ln["guest_no"] in guests or (ln["phone"] in phones and namesake(ln))}
        if more <= mine:
            break
        mine |= more

    person.lines = [ln for ln in lines if ln["line_id"] in mine]
    person.guest_nos = {ln["guest_no"] for ln in person.lines if ln["guest_no"]}
    others = [ln for ln in lines if ln["line_id"] not in mine]
    emails = {mail(ln) for ln in person.lines if mail(ln)} | ({email} if email else set())
    phones = {ln["phone"] for ln in person.lines if ln["phone"]} | ({phone} if phone else set())
    person.shared_emails = emails & {mail(ln) for ln in others}
    person.emails = emails - person.shared_emails
    person.phones = phones - {ln["phone"] for ln in others}
    person.name_is_shared = any(namesake(ln) for ln in others)

    claimed = request.get("second_email", "").strip().lower()
    if claimed and claimed not in emails:
        person.status = "person_part"
        person.left.append("The second address is not tied to this guest by guest number or phone.")
    return person


def _hits(wh, column, terms):
    schema_table, name = column.rsplit(".", 1)
    return [row[0] for row in wh.rows(
        f"select {name} from {schema_table} where " + " or ".join([f"contains(lower({name}), ?)"] * len(terms)),
        [t.lower() for t in terms])]


def text_columns(wh):
    return [f"{s}.{t}.{c}" for s, t, c in wh.rows(
        "select table_schema, table_name, column_name from information_schema.columns "
        "where data_type = 'VARCHAR' and table_schema <> 'privacy' order by all")]


def two_looks(wh, person):
    """Look by the catalog, then through every text column. Returns (by catalog, by search) as column -> rows."""
    terms = sorted(person.terms() | person.shared_emails)
    if not terms:
        return {}, {}
    everywhere = {c: len(h) for c in text_columns(wh) if (h := _hits(wh, c, terms))}
    known = {c: n for c, n in everywhere.items() if c in catalog.personal_columns()}
    return known, everywhere
