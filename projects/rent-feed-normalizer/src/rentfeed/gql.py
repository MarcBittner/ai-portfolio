import strawberry

from .state import store


@strawberry.type
class Unit:
    property: str
    unit: str
    bedrooms: int
    rent: float
    status: str
    as_of: str
    source: str


@strawberry.type
class Property:
    code: str
    name: str
    units_total: int
    occupancy: float
    avg_rent: float

    @strawberry.field
    def units(self, status: str | None = None, limit: int = 50) -> list[Unit]:
        sql = (
            "SELECT * FROM units WHERE property = ?"
            + (" AND status = ?" if status else "")
            + " ORDER BY unit LIMIT ?"
        )
        args = (self.code, status, min(limit, 500)) if status else (self.code, min(limit, 500))
        return [
            Unit(
                property=r["property"],
                unit=r["unit"],
                bedrooms=r["bedrooms"],
                rent=r["rent_cents"] / 100,
                status=r["status"],
                as_of=r["as_of"],
                source=r["source"],
            )
            for r in store.q(sql, args)
        ]


@strawberry.type
class Run:
    id: int
    feed: str
    read: int
    inserted: int
    updated: int
    unchanged: int
    stale: int
    rejected: int


PROPERTY_SQL = """
SELECT p.code, p.name, COUNT(u.unit) AS n,
       COALESCE(AVG(u.status = 'occupied'), 0) AS occ, COALESCE(AVG(u.rent_cents), 0) AS avg_rent
FROM properties p LEFT JOIN units u ON u.property = p.code AND u.source != 'bulk' GROUP BY p.code ORDER BY p.code"""


@strawberry.type
class Query:
    @strawberry.field
    def properties(self) -> list[Property]:
        return [
            Property(
                code=r["code"],
                name=r["name"],
                units_total=r["n"],
                occupancy=round(r["occ"], 3),
                avg_rent=round(r["avg_rent"] / 100, 2),
            )
            for r in store.q(PROPERTY_SQL)
        ]

    @strawberry.field
    def runs(self, limit: int = 20) -> list[Run]:
        return [
            Run(**r)
            for r in store.q(
                "SELECT id, feed, read, inserted, updated, unchanged, stale, rejected FROM runs ORDER BY id DESC LIMIT ?",
                (min(limit, 100),),
            )
        ]


schema = strawberry.Schema(Query)
