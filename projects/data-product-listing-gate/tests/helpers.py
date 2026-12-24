from datetime import date

from listinggate.case import Files, load_case, sample_files

AS_OF = date(2026, 12, 21)
UR = "ops_prod.gold.unit_readiness"
PM = "ops_prod.silver.personnel"
ROSTER = "ops_prod.gold.duty_roster"
EXTRACT = "ops_prod.share.readiness_extract"


def sample(**changes):
    files = sample_files()
    return files.model_copy(update=changes)


def sample_case(as_of=AS_OF, **changes):
    return load_case(sample(**changes), as_of)


def tiny(sql, groups="", lineage="", columns="", requests="", as_of=AS_OF):
    """A small case: only the rows, the header lines are added here."""
    return load_case(
        Files(
            sql=sql,
            groups="group,member\n" + groups,
            lineage="source_table_full_name,source_column_name,target_table_full_name,target_column_name\n" + lineage,
            columns="data_product,table,column,category,status,steward\n" + columns,
            requests="request_id,asset,grantee,clear_categories,status,expires,purpose\n" + requests,
        ),
        as_of,
    )
