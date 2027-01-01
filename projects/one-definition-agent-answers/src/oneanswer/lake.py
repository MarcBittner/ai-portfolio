"""Raw, cleaned and curated Delta tables, and the gate between a load and the curated table."""

import datetime as dt
from dataclasses import dataclass
from pathlib import Path

import polars as pl
from deltalake import DeltaTable, write_deltalake

from oneanswer import contract as signs
from oneanswer import seed

LOADS = ("arrived", "renamed", "empty_ids")


@dataclass(frozen=True)
class LoadState:
    held: bool
    reasons: list[str]
    checks: list[str]
    curated_version: int
    through: dt.date
    arrived_at: dt.datetime
    age_hours: int


def check(frames: dict[str, pl.DataFrame], contract: dict) -> tuple[list[str], list[str]]:
    """What the contract asks of a load: the columns it names, and its quality rules. Returns (failed, passed)."""
    failed, passed = [], []
    for name, frame in frames.items():
        properties = signs.table(contract, name)["properties"]
        missing = [p["name"] for p in properties if p["name"] not in frame.columns]
        extra = [c for c in frame.columns if c not in {p["name"] for p in properties}]
        if missing:
            failed.append(f"{name}: column {', '.join(missing)} is missing; {', '.join(extra) or 'nothing'} "
                          "arrived that the data contract does not name.")
        else:
            passed.append(f"{name}: all {len(properties)} named columns are there.")
        for prop in properties:
            if prop["name"] not in frame.columns:
                continue
            column = frame[prop["name"]]
            if prop.get("required") and column.null_count():
                failed.append(f"{name}: required column {prop['name']} has {column.null_count()} empty values.")
            for rule in prop.get("quality", []):
                share = 100 * column.null_count() / max(frame.height, 1)
                line = (f"{name}: {prop['name']} is empty in {share:.1f} percent of rows "
                        f"(at most {rule['mustBeLessOrEqualTo']}).")
                (failed if share > rule["mustBeLessOrEqualTo"] else passed).append(line)
    return failed, passed


def clean(lms: pl.DataFrame, hr: pl.DataFrame, pass_mark: int) -> tuple[pl.DataFrame, pl.DataFrame]:
    """UTC times become the firm's local dates; a test counts as passed from the pass mark."""
    parts = []
    for firm, (_, zone) in seed.FIRMS.items():
        parts.append(lms.filter(pl.col("client_id") == firm).select(
            "attempt_id", "account_id", "staff_no", "client_id", "course_code",
            pl.when(pl.col("test_score") >= pass_mark).then(
                pl.col("tested_at").dt.convert_time_zone(zone).dt.date()).alias("passed_on"),
            pl.col("last_page_at").dt.convert_time_zone(zone).dt.date().alias("last_page_on")))
    people = hr.select("staff_no", "client_id", "job_title", "home_clinic", "hired_on", "left_on")
    return pl.concat(parts), people


def curate(attempts: pl.DataFrame, people: pl.DataFrame, through: dt.date) -> pl.DataFrame:
    """One row for each person of each firm, whatever the number of attempts, logins or clinics."""
    latest = (attempts.filter(pl.col("course_code") == seed.COURSE)
              .group_by("client_id", "staff_no")
              .agg(pl.col("passed_on").filter(pl.col("passed_on") <= through).max(),
                   pl.col("last_page_on").filter(pl.col("last_page_on") <= through).max()))
    return (people.join(latest, on=["client_id", "staff_no"], how="left")
            .with_columns((pl.col("left_on").is_null() | (pl.col("left_on") > through)).alias("employed"))
            .select("client_id", "staff_no", "job_title", "home_clinic", "employed", "passed_on", "last_page_on")
            .sort("client_id", "staff_no"))


class Lake:
    """One folder of Delta tables for each way tonight's load can arrive, all built by the same steps."""

    def __init__(self, root: Path, states: dict[str, LoadState]):
        self.root, self._states = root, states

    @classmethod
    def build(cls, root: Path) -> "Lake":
        contract = signs.for_signs(signs.Signs())
        states = {}
        for kind in LOADS:
            folder, version = root / kind, -1
            for night, (lms, hr) in enumerate(seed.loads(kind)):
                raw = {"lms_attempts": lms, "hr_people": hr}
                for name, frame in raw.items():
                    write_deltalake(folder / "raw" / name, frame, mode="overwrite", schema_mode="overwrite")
                failed, passed = check(raw, contract)
                if not failed:
                    attempts, people = clean(lms, hr, signs.setting(contract, "passMark"))
                    write_deltalake(folder / "cleaned" / "attempts", attempts, mode="overwrite")
                    write_deltalake(folder / "cleaned" / "people", people, mode="overwrite")
                    write_deltalake(folder / "curated" / signs.CURATED, curate(attempts, people, seed.THROUGH[night]),
                                    mode="overwrite", partition_by=["client_id"])
                    version, good = version + 1, night
            age = seed.NOW - seed.ARRIVALS[good]
            states[kind] = LoadState(bool(failed), failed, passed, version, seed.THROUGH[good], seed.ARRIVALS[good],
                                     int(age.total_seconds() // 3600))
        write_deltalake(root / "raw_old_export" / "EXP_07", seed.OLD_EXPORT, mode="overwrite")
        return cls(root, states)

    def state(self, load: str) -> LoadState:
        return self._states[load]

    def raw(self, load: str, name: str) -> pl.DataFrame:
        """The last accepted raw load: a held load stays on file but nothing is counted from it."""
        path = str(self.root / load / "raw" / name)
        table = DeltaTable(path, version=0 if self._states[load].held else None)
        return pl.read_parquet(table.file_uris(), hive_partitioning=False)

    def curated(self, firm: str, load: str, version: int | None = None) -> tuple[pl.DataFrame, list[str]]:
        """Rows of one firm, and the files opened. Other firms' files are left closed, not filtered afterwards."""
        version = self._states[load].curated_version if version is None else version
        table = DeltaTable(str(self.root / load / "curated" / signs.CURATED), version=version)
        files = table.file_uris(file_pruning_predicate=[("client_id", "=", firm)])
        columns = [f.name for f in table.schema().fields]
        if not files:
            kinds = {"employed": pl.Boolean, "passed_on": pl.Date, "last_page_on": pl.Date}
            return pl.DataFrame(schema={c: kinds.get(c, pl.String) for c in columns}), []
        # A partition column lives in the folder name, not in the file.
        frame = pl.read_parquet(files, hive_partitioning=False).with_columns(pl.lit(firm).alias("client_id"))
        return frame.select(columns), files
